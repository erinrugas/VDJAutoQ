#!/usr/bin/env python3
"""Experimental AutoCue v0.9: local MP3 copies, conservative model fusion.
No training, no XML writes. Separate output copies are the default.
"""
import argparse, hashlib, json, os, shutil, statistics, subprocess, tempfile, sys, importlib.util
from pathlib import Path
from contextlib import redirect_stdout, redirect_stderr, nullcontext
import time, traceback
from . import __version__
from .refine import normalized_grid, measure_bass, refine
from .profiles import PROFILES, profile_cues
from . import modern_ui, safety
from .musical import classify
from .transitions import measure_bands, improve
from .arrangement import measure_arrangement, adapt
from .groove import measure_rhythm, select_groove
from .discovery import discover
from .engine_batch import distinct_stem_batches

HOME=Path.home()
NAMES=['Mix In','Build','Drop 1','Breakdown','Build 2','Drop 2','Mix Out','End']
COLORS=['00FF00','FFFF00','FF0000','3388FF','FFA500','FF0000','A855F7','9CA3AF']
def load(p): return json.loads(p.read_text(encoding='utf-8'))
def save(p,d):
    tmp=p.with_suffix('.tmp'); tmp.write_text(json.dumps(d,indent=2),encoding='utf-8'); tmp.replace(p)
def profile_report_paths(work, profile, selection, limit):
    stem=f'{profile}-{selection}-{limit}'
    return work/f'{stem}.cues.json', work/f'{stem}.evidence.json'

def write_failure_report(cache, failures):
    report=cache/'last-failures.json'
    try:
        cache.mkdir(parents=True,exist_ok=True)
        save(report,failures)
    except OSError as exc:
        print(f'Unable to save failed-track report: {exc}',file=sys.stderr)
        return False
    print(f'Failed-track report: {report}',file=sys.stderr)
    return True

def digest(p):
    with p.open('rb') as f: return hashlib.file_digest(f,'sha256').hexdigest()
def pcm_hash(p):
    return subprocess.check_output(['ffmpeg','-nostdin','-v','error','-i',str(p),'-map','0:a:0','-threads','1','-c:a','pcm_s32le','-f','hash','-hash','sha256','-'],text=True).strip()
def nearest(t,grid): return min(grid,key=lambda x:abs(x-t))

def select(raw, structure, grid, duration):
    grid=sorted(set(float(t) for t in grid if 0<=float(t)<duration))
    if len(grid)<4: raise ValueError('Insufficient downbeats')
    bar=statistics.median(b-a for a,b in zip(grid,grid[1:])); tol=min(.5,bar/4)
    segments=[s for s in structure['segments'] if s['end']-s['start']>=.1]
    boundaries=[(float(s['start']),s['label'].lower()) for s in segments]
    candidates=[]
    for c in raw:
        t=float(c['ms'])/1000; label=c['label'].upper(); g=nearest(t,grid)
        if not 0<=t<duration: continue
        # Do not move a model cue by a full beat or bar. Discard ambiguous alignment.
        if abs(g-t)>tol: continue
        b,bl=min(boundaries,key=lambda x:abs(x[0]-t),default=(float('inf'),''))
        candidates.append(dict(t=g,label=label,raw=t,section=bl,gap=abs(b-t),agree=abs(b-t)<=.15))
    candidates.sort(key=lambda c:c['t']); slots={}; evidence={}
    def put(slot,t,why):
        if 0<=t<duration and all(abs(t-v)>.06 for v in slots.values()): slots[slot]=t; evidence[slot]=why
    def choose(items):
        # Favor independent boundary support, then earliest eligible DJ prediction.
        return min(items,key=lambda c:(not c['agree'],c['t']),default=None)
    def add(slot,c):
        if c: put(slot,c['t'],f"CUE-DETR {c['label']} {c['raw']:.3f}s; nearest structure {c['section']} gap {c['gap']:.3f}s")
    intro=next((c for c in candidates if c['label']=='INTRO' and c['t']<=bar*4),None)
    put(1,intro['t'] if intro else grid[0],'CUE-DETR intro or first detected downbeat')
    outro_start=min((t for t,l in boundaries if l=='outro' and t>duration*.5),default=duration)
    drops=[c for c in candidates if c['label']=='DROP' and slots[1]+bar<=c['t']<min(duration-bar*4,outro_start-.15)]
    # First chronological usable drop, not a much later drop just because models agree.
    d1=next(iter(drops),None); add(3,d1)
    if d1:
        builds=[c for c in candidates if c['label']=='BUILD' and slots[1]<c['t']<d1['t']]
        add(2,choose(builds))
        # A second drop requires an intervening explicit break or build, not just another chorus.
        later=[c for c in drops if c['t']>=d1['t']+bar*4 and any(d1['t']<b['t']<c['t'] and b['label'] in ('BREAK','BREAKDOWN','BUILD') for b in candidates)]
        d2=choose(later); add(6,d2)
        if d2:
            br=choose([c for c in candidates if c['label'] in ('BREAK','BREAKDOWN') and d1['t']<c['t']<d2['t']]); add(4,br)
            add(5,choose([c for c in candidates if c['label']=='BUILD' and (br['t'] if br else d1['t'])<c['t']<d2['t']]))
    last=max(slots.values()); end=grid[-1]
    # Outro is a structural cue, not automatically a drop or build.
    outs=[nearest(t,grid) for t,l in boundaries if l=='outro' and t>last and end-t>=bar*4]
    if outs: put(7,outs[0],'All-In-One outro, aligned to Beat This downbeat')
    else: add(7,choose([c for c in candidates if c['label']=='OUTRO' and last<c['t']<=end-bar*4]))
    put(8,end,'Last detected downbeat (not physical EOF)')
    return [dict(index=i-1,ms=round(t*1000),label=NAMES[i-1],color=COLORS[i-1]) for i,t in sorted(slots.items())],evidence

def run_engine(command, *, cwd, log, verbose=False):
    """Keep child output in a per-track log unless verbose is requested."""
    begin=time.monotonic()
    with log.open('a', encoding='utf-8') as stream:
        stream.write(f'\nEngine: {command[0]}\n')
        stream.flush()
        if verbose:
            subprocess.run(command, cwd=cwd, check=True)
        else:
            subprocess.run(command, cwd=cwd, check=True, stdout=stream, stderr=subprocess.STDOUT)
        stream.write(f'Engine elapsed: {time.monotonic()-begin:.2f}s\n')

def main():
    try:
        return run_main()
    except (KeyboardInterrupt, EOFError):
        print('\nCancelled. Completed exports and saved caches retained.',file=sys.stderr)
        return 130

def run_main(argv=None):
    p=argparse.ArgumentParser(prog='autoq',description=__doc__)
    p.add_argument('source',type=Path,nargs='?',help='Source folder; recursively scan MP3 files'); p.add_argument('--output',type=Path,help='Separate export folder (default: source name + " - AutoCued")')
    p.add_argument('--limit',type=int,default=0,help='0 = unlimited (default)'); p.add_argument('--threads',type=int,default=4,help='CPU thread setting, 1–16 (default: 4)')
    p.add_argument('--preview',action='store_true',help='Analyze and save evidence JSON without exporting MP3s'); p.add_argument('--version',action='version',version=f'VDJAutoQ {__version__}'); p.add_argument('--doctor',action='store_true',help='Check required tools and Python modules')
    p.add_argument('--cue-fighter-dir',type=Path,default=Path(os.getenv('AUTOQ_CUE_FIGHTER_DIR',str(HOME/'cue-fighter'))),help='Cue Fighter checkout directory (AUTOQ_CUE_FIGHTER_DIR; default: ~/cue-fighter)')
    p.add_argument('--structure-cli',type=Path,default=Path(os.getenv('AUTOQ_STRUCTURE_CLI',str(HOME/'AutoCue-Structure/.venv/bin/all-in-one-infer'))),help='All-In-One executable (AUTOQ_STRUCTURE_CLI)')
    p.add_argument('--cache-dir',type=Path,default=Path(os.getenv('AUTOQ_CACHE_DIR',str(HOME/'AutoCue-V9-Cache'))),help='Analysis and logs directory (AUTOQ_CACHE_DIR; default: ~/AutoCue-V9-Cache)')
    p.add_argument('--profile', choices=PROFILES, default='autoq', help='Cue layout: autoq (default), native, structure, hybrid')
    p.add_argument('--max-profile-cues', type=int, choices=range(1,17), default=8, metavar='N', help='Alternative profiles: export up to N selected cues (1–16, default 8); full candidate list stays cached')
    output_mode=p.add_mutually_exclusive_group()
    output_mode.add_argument('-v','--verbose',action='store_true',help='Show engine output, cue timestamps and paths')
    output_mode.add_argument('-q','--quiet',action='store_true',help='Show only final summary and errors during analysis')
    updates=p.add_mutually_exclusive_group()
    updates.add_argument('--update',action='store_true',help='Install a newer published VDJAutoQ wheel')
    updates.add_argument('--check-update',action='store_true',help='Check for a newer version without installing')
    p.add_argument('--pre',action='store_true',help='Include pre-releases when checking or updating (alpha/beta/RC installs already include them)')
    p.add_argument('--install-ui',action='store_true',help='Install optional lightweight terminal UI dependencies in the current venv')
    p.add_argument('--interactive',action='store_true',help='Open terminal setup wizard')
    p.add_argument('--selection',choices=('chronological','balanced','musical'),default='balanced',help='Alternative profile selection across the track (default: balanced)')
    p.add_argument('--in-place',action='store_true',help='Replace original MP3 only after verification; mandatory backup')
    p.add_argument('--backup',action='store_true',help='Explicitly acknowledge mandatory in-place backup')
    p.add_argument('--force',action='store_true',help='Reprocess existing output files; requires --overwrite-cues')
    p.add_argument('--overwrite-cues',action='store_true',help='Allow replacement of existing Serato cues')
    p.add_argument('--repair-tags',action='store_true',help='Normalize recoverable Markers2 envelope on staged copy; requires --overwrite-cues')
    speed=p.add_mutually_exclusive_group()
    speed.add_argument('--fast',action='store_true',help='Use baseline selection without extra bass refinement')
    speed.add_argument('--accurate',action='store_true',help='Use experimental whole-song musical classification (default)')
    p.add_argument('--device',choices=('auto','cpu','cuda'),default='cpu',help='Beat This device; external engines remain CPU-managed')
    p.add_argument('--batch-size',type=int,choices=range(1,17),default=1,metavar='N',help='Opt-in CUE-DETR and All-In-One multi-track processing for up to N uncached tracks per invocation (default 1)')
    a=p.parse_args(argv)
    if a.install_ui:
        if a.source is not None or a.update or a.check_update or a.doctor or a.interactive:
            p.error('Use --install-ui as a separate maintenance command')
        try:
            return modern_ui.install_ui()
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            print(f'UI installation failed: {exc}',file=sys.stderr)
            return 1
    if a.interactive or (argv is None and len(sys.argv)==1 and sys.stdin.isatty()):
        if not sys.stdin.isatty(): p.error('Interactive mode requires a terminal')
        from .wizard import wizard
        args=wizard()
        return run_main(args) if args is not None else 0
    if a.update or a.check_update:
        if a.source is not None or a.doctor: p.error('Use update commands separately from analysis or --doctor')
        from .update import run_update
        return run_update(__version__,check_only=a.check_update,include_pre=a.pre)
    if a.pre: p.error('--pre requires --update or --check-update')
    root=a.cue_fighter_dir.expanduser().resolve(); aio=a.structure_cli.expanduser(); uv=shutil.which('uv') or str(HOME/'.local/bin/uv'); writer=root/'target/release/cue-fighter'
    checks={'FFmpeg':bool(shutil.which('ffmpeg')),'uv':os.access(uv,os.X_OK),'Cue Fighter detector':(root/'detect_cues.py').is_file(),'Cue Fighter writer':os.access(writer,os.X_OK),'All-In-One CLI':os.access(aio,os.X_OK),'Beat This':importlib.util.find_spec('beat_this') is not None,'PyTorch':importlib.util.find_spec('torch') is not None,'SoundFile':importlib.util.find_spec('soundfile') is not None}
    if a.doctor:
        for name,ok in checks.items(): print(f'{"OK" if ok else "MISSING"}: {name}')
        return int(not all(checks.values()))
    if a.source is None: p.error('source folder required (or use --doctor)')
    if a.batch_size>1 and (a.in_place or a.force): p.error('--batch-size > 1 is supported only for preview or new output copies')
    if a.in_place and (a.output is not None or a.preview): p.error('--in-place conflicts with --output and --preview')
    if a.backup and not a.in_place: p.error('--backup requires --in-place')
    if (a.force or a.repair_tags) and not a.overwrite_cues: p.error('--force and --repair-tags require --overwrite-cues')
    if not a.preview and importlib.util.find_spec('mutagen') is None:
        print('Metadata verification requires a lightweight dependency (mutagen).',file=sys.stderr)
        if not sys.stdin.isatty() or input('Install UI and metadata dependencies now? [y/N] ').strip().lower() not in ('y','yes'):
            p.error('Run autoq --install-ui first')
        try:
            modern_ui.install_ui()
        except (OSError, RuntimeError, subprocess.CalledProcessError) as exc:
            p.error(f'Metadata dependencies unavailable: {exc}; run autoq --install-ui')
        importlib.invalidate_caches()
        if importlib.util.find_spec('mutagen') is None: p.error('Metadata dependency not found after installation')
    if a.output is None: a.output=a.source.expanduser().resolve().with_name(a.source.expanduser().resolve().name+' - AutoCued'+(' - '+a.profile+' - '+a.selection if a.profile!='autoq' else ''))
    if not all(checks.values()): p.error('Missing dependencies: '+', '.join(k for k,v in checks.items() if not v)+'; run autoq --doctor')
    src=a.source.expanduser().resolve(); out=src if a.in_place else a.output.expanduser().resolve(); cache=a.cache_dir.expanduser().resolve(); old=HOME/'AutoCue-Hybrid-Preview'
    if cache==src or cache.is_relative_to(src) or (not a.in_place and (cache==out or cache.is_relative_to(out))): p.error('Cache must be outside music and output folders')
    if not src.is_dir() or a.limit<0 or not 1<=a.threads<=16 or (not a.in_place and (out==src or out.is_relative_to(src) or src.is_relative_to(out))): p.error('Use separate, non-overlapping source and output directories; limit >= 0')
    if not shutil.which('ffmpeg'): p.error('ffmpeg not found')
    for x in (uv,writer,aio):
        if not Path(x).is_file(): p.error(f'Missing executable: {x}')
    os.environ.update(OMP_NUM_THREADS=str(a.threads),MKL_NUM_THREADS=str(a.threads),OPENBLAS_NUM_THREADS=str(a.threads))
    import torch, soundfile as sf
    from beat_this.inference import File2Beats
    beat_device='cuda' if a.device in ('auto','cuda') and torch.cuda.is_available() else 'cpu'
    if a.device=='cuda' and beat_device!='cuda': p.error('CUDA/ROCm is not available in the installed PyTorch environment; use --device cpu or auto')
    if not a.quiet: print(f'Beat This device: {beat_device}; external engine device selection is independent',flush=True)
    torch.set_num_threads(a.threads); torch.set_num_interop_threads(1); model=None
    files=sorted(f for f in src.rglob('*') if f.is_file() and not f.is_symlink() and not f.name.startswith('._') and f.suffix.lower()=='.mp3' and f.resolve().is_relative_to(src)); files=files[:a.limit] if a.limit else files
    started=time.monotonic(); ok=skip=fail=0; failures=[]
    if not a.quiet: print(f'VDJAutoQ {__version__} | {len(files)} MP3 files | {a.threads} CPU threads'+(' | Preview' if a.preview else ''),flush=True)
    if not files: print('No MP3 files found'); return 1
    # Only prefetch uncached analysis for tracks that will actually be processed.
    # Default remains one song at a time; batch mode amortizes detector startup.
    prefetched={}
    if a.batch_size>1 and not a.in_place and not a.force:
        pending=[]; structure_pending=[]
        for f in files:
            dest=out/f.relative_to(src)
            if not a.preview and (dest.exists() or dest.is_symlink()): continue
            try:
                if not a.preview and not a.overwrite_cues and safety.marker_frames(f): continue
                sha=digest(f); work=cache/sha
                if not (work/'structure.json').exists(): structure_pending.append(f)
                if not (work/'analysis.json').exists(): pending.append(f)
            except Exception: continue
        for batch in distinct_stem_batches(pending,a.batch_size):
            cache.mkdir(parents=True,exist_ok=True)
            try:
                with tempfile.TemporaryDirectory(dir=cache) as td:
                    if not a.quiet: print(f'Prefetching detector candidates for {len(batch)} tracks',flush=True)
                    hashes={f:digest(f) for f in batch}
                    run_engine([str(uv),'run','--python','3.12','--index','https://download.pytorch.org/whl/cpu','detect_cues.py',*[str(f) for f in batch],'-s','0.5','--snap','off','--max-cues','64','-o',td],cwd=root,log=cache/'batch-detector.log',verbose=a.verbose)
                    for f in batch:
                        result=Path(td)/(f.stem+'.cues.json')
                        if result.is_file():
                            # Record source hash before accepting prefetched data below.
                            if digest(f)==hashes[f]:
                                prefetched[f]=(hashes[f],load(result)['cues'])
            except (OSError,ValueError,KeyError,subprocess.CalledProcessError):
                if not a.quiet: print('Batch prefetch failed; retrying tracks individually.',flush=True)
        for batch in distinct_stem_batches(structure_pending,a.batch_size):
            cache.mkdir(parents=True,exist_ok=True)
            try:
                with tempfile.TemporaryDirectory(dir=cache) as td:
                    hashes={f:digest(f) for f in batch}
                    if not a.quiet: print(f'Prefetching All-In-One structure for {len(batch)} tracks',flush=True)
                    run_engine([str(aio),*[str(f) for f in batch],'--device','cpu','--out-dir',td],cwd=td,log=cache/'batch-structure.log',verbose=a.verbose)
                    for f in batch:
                        result=Path(td)/(f.stem+'.json')
                        if not result.is_file() or digest(f)!=hashes[f]: continue
                        data=load(result)
                        if 'segments' not in data or 'downbeats' not in data: continue
                        # Upstream JSON includes the source path; do not infer association from stem alone.
                        if not data.get('path') or Path(data['path']).resolve()!=f.resolve(): continue
                        work=cache/hashes[f]; work.mkdir(parents=True,exist_ok=True)
                        save(work/'structure.json',data)
            except (OSError,ValueError,KeyError,subprocess.CalledProcessError):
                if not a.quiet: print('Structure prefetch failed; retrying tracks individually.',flush=True)
    with (modern_ui.batch_progress(len(files)) if modern_ui.enabled() and not a.quiet and not a.verbose else nullcontext()) as progress:
        for i,f in enumerate(files,1):
            log=None; track_start=time.monotonic(); prefix=f'[{i}/{len(files)}]'
            if progress: progress.stage(f.name)
            try:
                dest=out/f.relative_to(src)
                if not a.preview and not a.in_place and not a.force and (dest.exists() or dest.is_symlink()):
                    skip+=1
                    if not a.quiet: print(f'{prefix} Skipped: {f.name} (already exported)',flush=True)
                    continue
                if a.in_place and (f.with_name(f.name+'.autoq.bak').exists() or f.with_name(f.name+'.autoq.bak').is_symlink()):
                    skip+=1
                    if not a.quiet: print(f'{prefix} Skipped: {f.name} (backup exists)',flush=True)
                    continue
                if not a.preview and not a.overwrite_cues and safety.marker_frames(f):
                    skip+=1
                    if not a.quiet: print(f'{prefix} Skipped: {f.name} (existing Serato cues)',flush=True)
                    continue
                if not dest.resolve().is_relative_to(out): raise ValueError('Unsafe destination path')
                if not a.quiet and not progress: print(f'{prefix} Analyzing: {f.name}',flush=True)
                sha=digest(f); key=hashlib.sha256(str(f).encode()).hexdigest()[:12]; work=cache/sha; work.mkdir(parents=True,exist_ok=True)
                log=work/'engine.log'
                log.write_text('',encoding='utf-8')
                analysis=work/'analysis.json'; structurefile=work/'structure.json'; data=load(analysis) if analysis.exists() else {}
                if data.get('sha256')!=sha or data.get('schema')!=1:
                    prior=old/key/'v6-analysis.json'; data=load(prior) if prior.exists() else {}
                    if data.get('sha256')!=sha or data.get('schema')!=1:
                        pref=prefetched.pop(f,None)
                        if pref is not None and pref[0]==sha:
                            raw=pref[1]
                        else:
                            with tempfile.TemporaryDirectory(dir=work) as td:
                                run_engine([str(uv),'run','--python','3.12','--index','https://download.pytorch.org/whl/cpu','detect_cues.py',str(f),'-s','0.5','--snap','off','--max-cues','64','-o',td],cwd=root,log=log,verbose=a.verbose)
                                raw=load(Path(td)/(f.stem+'.cues.json'))['cues']
                        if a.verbose:
                            if model is None: model=File2Beats(checkpoint_path='final0',device=beat_device,dbn=False)
                            _,down=model(str(f))
                        else:
                            with log.open('a',encoding='utf-8') as stream, redirect_stdout(stream), redirect_stderr(stream):
                                if model is None: model=File2Beats(checkpoint_path='final0',device=beat_device,dbn=False)
                                _,down=model(str(f))
                        data=dict(schema=1,sha256=sha,beat_device=beat_device,duration=sf.info(str(f)).duration,downbeats=[float(t) for t in down],candidates=raw)
                    if digest(f)!=sha: raise ValueError('Source changed during analysis; cache not saved')
                    save(analysis,data)
                if not structurefile.exists():
                    with tempfile.TemporaryDirectory(dir=work) as td:
                        run_engine([str(aio),str(f),'--device','cpu','--out-dir',td],cwd=work,log=log,verbose=a.verbose)
                        results=[]
                        for j in Path(td).rglob('*.json'):
                            d=load(j)
                            if 'segments' in d and 'downbeats' in d: results.append(d)
                        if len(results)!=1: raise ValueError('Expected exactly one structure JSON')
                        if digest(f)!=sha: raise ValueError('Source changed during structure analysis; cache not saved')
                        save(structurefile,results[0])
                structure=load(structurefile)
                if a.profile == 'autoq':
                    cues,evidence=select(data['candidates'],structure,data['downbeats'],data['duration'])
                    grid=normalized_grid(data['downbeats'],data['duration'])
                    try:
                        if a.fast: raise StopIteration
                        bassfile=work/'bass-v1.json'
                        cached=load(bassfile) if bassfile.exists() else {}
                        if cached.get('grid')!=grid or len(cached.get('values',[]))!=len(grid)-1:
                            cached=dict(grid=grid,values=measure_bass(f,grid))
                            if digest(f)!=sha: raise ValueError('Source changed during bass analysis; cache not saved')
                            save(bassfile,cached)
                        cues,evidence=refine(data['candidates'],structure,grid,data['duration'],cached['values'],cues,evidence)
                        cues,evidence=classify(data['candidates'],structure,grid,data['duration'],cached['values'],cues,evidence)
                        bandsfile=work/'bands-v1.json'
                        bands=load(bandsfile) if bandsfile.exists() else {}
                        if bands.get('grid')!=grid or len(bands.get('values',[]))!=len(grid)-1:
                            bands=dict(grid=grid,values=measure_bands(f,grid))
                            if digest(f)!=sha: raise ValueError('Source changed during band analysis')
                            save(bandsfile,bands)
                        cues,evidence=improve(data['candidates'],structure,grid,bands['values'],cues,evidence)
                        arrangementfile=work/'arrangement-v1.json'
                        arrangement=load(arrangementfile) if arrangementfile.exists() else {}
                        if arrangement.get('grid')!=grid or len(arrangement.get('values',[]))!=len(grid)-1:
                            arrangement=dict(grid=grid,values=measure_arrangement(f,grid))
                            if digest(f)!=sha: raise ValueError('Source changed during arrangement analysis')
                            save(arrangementfile,arrangement)
                        cues,evidence=adapt(data['candidates'],structure,grid,arrangement['values'],cues,evidence)
                        rhythmfile=work/'rhythm-v1.json'
                        rhythm=load(rhythmfile) if rhythmfile.exists() else {}
                        if rhythm.get('grid')!=grid or len(rhythm.get('values',[]))!=len(grid)-1:
                            rhythm=dict(grid=grid,values=measure_rhythm(f,grid))
                            if digest(f)!=sha: raise ValueError('Source changed during rhythmic analysis')
                            save(rhythmfile,rhythm)
                        cues,evidence=select_groove(data['candidates'],structure,grid,arrangement['values'],rhythm['values'],cues,evidence)
                        cues,evidence=discover(data['candidates'],structure,grid,arrangement['values'],rhythm['values'],bands['values'],cues,evidence)
                    except StopIteration:
                        pass
                    except Exception:
                        # Supporting audio evidence is optional; do not discard a usable
                        # pretrained-model result if the extra feature cannot be measured.
                        with log.open('a',encoding='utf-8') as stream:
                            stream.write('Refinement unavailable; using baseline selector.\n')
                            traceback.print_exc(file=stream)
                        if a.verbose: print('Refinement unavailable; using baseline selector.',file=sys.stderr)
                    result=work/('fusion-fast.cues.json' if a.fast else 'fusion-alpha9.cues.json')
                    evidence_path=work/('evidence-fast.json' if a.fast else 'evidence-alpha9.json')
                else:
                    cues,evidence=profile_cues(a.profile,data['candidates'],structure,data['duration'],a.max_profile_cues,a.selection)
                    result,evidence_path=profile_report_paths(work,a.profile,a.selection,a.max_profile_cues)
                    if evidence['truncated'] and not a.quiet:
                        print(f"{prefix} Exporting {len(cues)} of {evidence['candidate_count']} candidates; full list: {evidence_path}",flush=True)
                if digest(f)!=sha: raise ValueError('Source changed during analysis; result rejected')
                save(result,dict(meta=dict(source=str(f),version=__version__,profile=a.profile),cues=cues)); save(evidence_path,evidence)
                if a.verbose: print([(c['label'],c['ms']) for c in cues],flush=True)
                if not a.preview:
                    if not cues: raise ValueError('No cues to export')
                    dest.parent.mkdir(parents=True,exist_ok=True)
                    with tempfile.TemporaryDirectory(dir=dest.parent) as td:
                        tmp=Path(td)/f.name; shutil.copy2(f,tmp)
                        original_noncue=safety.noncue_markers(tmp)
                        if a.repair_tags and safety.marker_frames(tmp):
                            safety.repair_markers(tmp,writer)
                        run_engine([str(writer),'write',str(tmp),'--json',str(result),'--replace'],cwd=root,log=log,verbose=a.verbose)
                        safety.verify_markers(tmp,cues)
                        safety.verify_cues(writer,tmp,cues,repair=True)
                        safety.verify_noncue_markers(tmp,original_noncue)
                        if pcm_hash(f)!=pcm_hash(tmp): raise ValueError('Decoded audio differs; output rejected')
                        if digest(f)!=sha: raise ValueError('Source changed during processing; output rejected')
                        safety.publish(tmp,dest,f,sha,digest,in_place=a.in_place,force=a.force,backup=a.backup)
                    if a.verbose: print('Verified identical decoded audio:',dest,flush=True)
                ok+=1
                if not a.quiet: print(f'{prefix} Done: {len(cues)} cues | '+('Preview only' if a.preview else 'Audio verified')+f' | {time.monotonic()-track_start:.1f}s',flush=True)
                if not a.quiet and not progress and i<len(files):
                    print(f'  Estimated remaining: {(time.monotonic()-started)/i*(len(files)-i):.0f}s (varies with cache hits)',flush=True)
            except KeyboardInterrupt:
                print(f'\nCancelled: {ok} successful, {skip} skipped, {fail} failed; {len(files)-i+1} not completed. Resume using the same command.',file=sys.stderr,flush=True)
                return 130
            except Exception as e:
                fail+=1
                failures.append(dict(file=str(f),error=str(e),log=str(log) if log else None))
                if log is not None:
                    try:
                        with log.open('a',encoding='utf-8') as stream: traceback.print_exc(file=stream)
                    except OSError: pass
                print(f'{prefix} FAILED: {f.name}: {e if a.verbose else modern_ui.concise_error(e)}'+(f' | Log: {log}' if log else ''),file=sys.stderr,flush=True)
            finally:
                if progress: progress.completed(ok+skip+fail)
    if failures:
        write_failure_report(cache,failures)
    if modern_ui.enabled() and not a.quiet and not a.verbose:
        modern_ui.summary(ok,skip,fail,time.monotonic()-started,cache if a.preview else out,a.preview)
    else:
        print(f'{ok} successful, {skip} skipped, {fail} failed | {time.monotonic()-started:.1f}s',flush=True)
        print(f'Analysis: {cache}' if a.preview else f'Output: {out}',flush=True)
    return int(bool(fail))
if __name__=='__main__': raise SystemExit(main())

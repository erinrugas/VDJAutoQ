"""Experimental whole-track discovery from cached bar features, not a trained classifier."""
import math
import statistics
from .refine import NAMES, COLORS

def discover(raw, structure, grid, features, rhythm, bands, baseline, evidence):
    n=len(grid)-1
    why=dict(evidence)
    report=dict(experimental=True,method='all-downbeat discovery v1',changes={},candidates=[])
    why['_discovery']=report
    if n<16 or any(not math.isfinite(t) for t in grid) or any(b<=a for a,b in zip(grid,grid[1:])):
        report['decision']='Invalid or short downbeat grid'; return baseline,why
    for rows,width in ((features,22),(rhythm,34),(bands,3)):
        if len(rows)!=n or any(len(r)!=width or any(not math.isfinite(v) or v<0 for v in r) for r in rows):
            report['decision']='Missing or invalid audio features'; return baseline,why
    def quantile(values,q):
        return sorted(values)[int(q*(len(values)-1))]
    energy=[r[0] for r in features]
    ref=quantile(energy,.75)
    refs=[quantile([r[k] for r in rhythm],.75) for k in range(2)]
    active=[k for k,v in enumerate(refs) if v>1e-8]
    brefs=[quantile([r[k] for r in bands],.75) for k in range(3)]
    if ref<1e-6 or not active:
        report['decision']='Insufficient audible rhythmic evidence'; return baseline,why
    def avg(rows,a,b):
        return [statistics.mean(v) for v in zip(*rows[a:b])]
    def spectral(a,b):
        return .5*sum(abs(x-y) for x,y in zip(a[2:10],b[2:10]))+.25*sum(abs(x-y) for x,y in zip(a[10:],b[10:]))
    def pattern(a,b):
        return statistics.mean(.5*sum(abs(a[2+16*k+j]-b[2+16*k+j]) for j in range(16)) for k in active)
    points={}
    tol=min(.45,statistics.median(b-a for a,b in zip(grid,grid[1:]))/4)
    def add(t,kind,label):
        if not math.isfinite(t): return
        i=min(range(len(grid)),key=lambda j:abs(grid[j]-t))
        if abs(grid[i]-t)<=tol: points.setdefault(i,set()).add((kind,label))
    for c in raw: add(float(c['ms'])/1000,'cue',str(c['label']).upper())
    for s in structure.get('segments',[]): add(float(s['start']),'section',str(s['label']).lower())
    records={}
    for i in range(2,n-3):
        pre=avg(features,i-2,i); post=avg(features,i,i+4)
        rp=avg(rhythm,i-2,i); ra=avg(rhythm,i,i+4)
        before=avg(bands,i-2,i); after=avg(bands,i,i+4)
        gain=(post[0]-pre[0])/ref
        pulse=statistics.mean((ra[k]-rp[k])/refs[k] for k in active)
        bg=[(after[k]-before[k])/brefs[k] if brefs[k]>1e-6 else 0. for k in range(3)]
        novelty=spectral(pre,post)
        shift=pattern(rp,ra)
        stability=pattern(avg(rhythm,i,i+2),avg(rhythm,i+2,i+4))
        # Local boundary strength prevents selecting a window several bars
        # before a real transition merely because its lookahead includes it.
        local=spectral(features[i-1],features[i])+pattern(rhythm[i-1],rhythm[i])+abs(energy[i]-energy[i-1])/ref
        score=novelty+shift+.5*abs(gain)+.25*abs(pulse)+.2*local
        records[i]=dict(bar=i,seconds=grid[i],gain=gain,pulse=pulse,band_gain=bg,novelty=novelty,shift=shift,stability=stability,local=local,score=score,sources=sorted(points.get(i,set())),level=post[0]/ref)
    threshold=max(.22,quantile([r['score'] for r in records.values()],.80))
    local_floor=max(.045,quantile([r['local'] for r in records.values()],.65))
    for i,r in records.items():
        sources=set(map(tuple,r['sources']))
        conflict=any(('cue',l) in sources for l in ('BUILD','BREAK','BREAKDOWN','OUTRO')) or any(('section',l) in sources for l in ('bridge','outro','intro'))
        supported=('cue','DROP') in sources or ('section','chorus') in sources
        peak=r['local']>=max(records[j]['local'] for j in range(max(2,i-1),min(n-4,i+1)+1))-.000001
        impact=r['gain']>=.12 and (r['pulse']>=.10 or sum(v>=.12 for v in r['band_gain'])>=2)
        groove=r['shift']>=.14 and r['novelty']>=.10 and r['pulse']>=-.08 and r['gain']>=-.08
        r['arrival']=bool(not conflict and r['level']>=.55 and r['stability']<=.35 and r['score']>=threshold*(.8 if supported else 1) and r['local']>=local_floor and (peak or supported) and (impact or groove))
        r['breakdown']=bool(r['gain']<=-.10 and (r['pulse']<=-.12 or sum(v<=-.12 for v in r['band_gain'])>=2) and r['local']>=local_floor and r['score']>=threshold*.75 and (peak or bool(sources)))
        r['reason']='arrival evidence' if r['arrival'] else 'reduction evidence' if r['breakdown'] else 'insufficient directional or boundary evidence'
        r['phase_support']={str(k):sum(1 for j in points if j!=i and (j-i)%k==0) for k in (4,8,16,32)}
    report.update(threshold=threshold,local_floor=local_floor,candidates=list(records.values()))
    original={c['index']+1:c for c in baseline}
    slots={k:min(range(len(grid)),key=lambda j:abs(grid[j]-c['ms']/1000)) for k,c in original.items()}
    if 1 not in slots or 8 not in slots:
        report['decision']='Missing endpoint anchors'; return baseline,why
    start,end=slots[1],slots[8]
    outro=min([i for i,p in points.items() if i>n//2 and ('section','outro') in p]+[slots.get(7,end)])
    arrivals=[i for i,r in records.items() if start+2<=i<outro and end-i>=4 and r['arrival']]
    def quality(i):
        r=records[i]
        return r['score']+.08*bool(r['sources'])+.02*min(3,r['phase_support']['4'])
    def first_peak(options):
        first=min(options)
        return max((i for i in options if i<=first+1),key=lambda i:(quality(i),-i))
    def build_between(lo,hi):
        candidates=[]
        for i in range(max(2,lo+1,hi-16),hi-1):
            r=records.get(i)
            if not r or r['arrival'] or r['breakdown']: continue
            src=set(map(tuple,r['sources']))
            pre=avg(features,i,i+2); late=avg(features,hi-2,hi)
            p0=avg(rhythm,i,i+2); p1=avg(rhythm,hi-2,hi)
            growth=(late[0]-pre[0])/ref
            pulse=statistics.mean((p1[k]-p0[k])/refs[k] for k in active)
            explicit=('cue','BUILD') in src
            # A gradual rise must start below the eventual arrival; avoid
            # labeling a fully established groove as a buildup.
            if (explicit or (growth>=.08 and pulse>=.08 and r['local']>=local_floor*.6)) and pre[0]<avg(features,hi,hi+4)[0]*.97:
                candidates.append((i, .25*explicit+growth+.35*pulse+.03*min(3,r['phase_support']['4'])))
        return max(candidates,key=lambda x:(x[1],-x[0]))[0] if candidates else None
    def cycles(first):
        options=[]
        for second in arrivals:
            if second<first+8: continue
            breaks=[i for i,r in records.items() if first+4<=i<=second-2 and r['breakdown']]
            if not breaks: continue
            # Require sustained reduction before renewed arrival.
            for br in breaks:
                build=build_between(br,second)
                options.append((quality(second)+.5*quality(br)+.08*(build is not None),br,build,second))
        return options
    old=slots.get(3)
    earlier=[i for i in arrivals if old is None or i<=old-4]
    # Protect a credible existing first arrival. Only reconsider when it
    # lacks evidence or is demonstrably preceded by a full separate cycle.
    chosen=old
    if earlier:
        candidate=first_peak(earlier)
        old_supported=old in records and records[old]['arrival']
        prior_cycle=any(c[3]<=old+1 for c in cycles(candidate)) if old is not None else True
        if old is None or not old_supported or (old>start+(end-start)*.55 and prior_cycle):
            chosen=candidate
    if chosen is None:
        report['decision']='No sufficiently supported first arrival'; return baseline,why
    proposal=dict(slots)
    if chosen!=old:
        for k in (2,3,4,5,6): proposal.pop(k,None)
        proposal[3]=chosen
    # Reconstruct the remaining cycle only when the first arrival changed
    # or when missing pads can be filled without changing established ones.
    if 2 not in proposal:
        b=build_between(start,chosen)
        if b is not None: proposal[2]=b
    options=cycles(chosen)
    if 4 in proposal: options=[c for c in options if c[1]==proposal[4]]
    if 6 in proposal: options=[c for c in options if c[3]==proposal[6]]
    if 5 in proposal: options=[c for c in options if c[1]<proposal[5]<c[3]]
    if options:
        _,br,b,second=max(options,key=lambda c:(c[0],-c[3],-c[1]))
        proposal.setdefault(4,br)
        proposal.setdefault(6,second)
        if b is not None: proposal.setdefault(5,b)
    if 7 not in proposal:
        last=max(v for k,v in proposal.items() if k<7)
        outs=[i for i,r in records.items() if i>last and i>=n//2 and end-i>=4 and r['breakdown'] and ('section','outro') in set(map(tuple,r['sources']))]
        if outs: proposal[7]=outs[0]
    ordered=sorted(proposal.items())
    if any(a[1]>=b[1] for a,b in zip(ordered,ordered[1:])):
        report['decision']='Rejected nonchronological proposal'; return baseline,why
    # Do not discard useful established coverage merely to move a first drop.
    if len(proposal)<len(slots):
        report['decision']='Rejected proposal with lower coverage'; return baseline,why
    result=[]
    for k,i in ordered:
        if slots.get(k)==i:
            result.append(original[k]); continue
        reason='Independent downbeat discovery: '+NAMES[k-1]
        why[k]=reason
        report['changes'][str(k)]={'seconds':grid[i],'reason':reason,'confidence':'heuristic'}
        result.append(dict(index=k-1,ms=round(grid[i]*1000),label=NAMES[k-1],color=COLORS[k-1]))
    for k in slots.keys()-proposal.keys():
        why.pop(k,None); why.pop(str(k),None)
        report['changes'][str(k)]={'removed':True,'reason':'Superseded cycle'}
    if any(a['ms']>=b['ms'] for a,b in zip(result,result[1:])):
        report['decision']='Rejected exact timestamp ordering'; report['changes']={}
        return baseline,{**evidence,'_discovery':report}
    report['decision']='Selected supported cycle' if report['changes'] else 'Retained existing cues'
    return result,why

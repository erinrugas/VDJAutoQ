"""Experimental musical evidence, not a trained DJ classifier."""
import math
import statistics
from .refine import NAMES, COLORS

def meter_from_beats(beats, grid):
    import bisect
    beats=sorted(set(float(t) for t in beats if math.isfinite(float(t))))
    counts=[]
    for a,b in zip(grid,grid[1:]):
        n=bisect.bisect_left(beats,b-.07)-bisect.bisect_left(beats,a-.07)
        if 2<=n<=12: counts.append(n)
    if len(counts)<4: return None
    n=statistics.mode(counts)
    return n if counts.count(n)/len(counts)>=.75 else None

def phrase_evidence(points, start, index):
    # Relative bar phase only: infer support from actual model boundaries.
    return {str(n):sum(1 for j in points if j!=index and j>=start and (j-index)%n==0) for n in (4,8,16,32)}

def repetition_similarity(bass, a, b, length=4):
    x=bass[a:a+length]; y=bass[b:b+length]
    if len(x)!=length or len(y)!=length: return 0.0
    norm=max(max(x),max(y),1e-9)
    return max(0.0,1.0-sum(abs(u-v) for u,v in zip(x,y))/(length*norm))

def classify(raw, structure, grid, duration, bass, baseline, evidence):
    """Consider every supported section boundary, including repeated verses.
    Keep the existing selector when audio evidence is inadequate.
    """
    if len(grid)<9 or len(bass)!=len(grid)-1 or any(not math.isfinite(v) or v<0 for v in bass):
        return baseline,evidence
    ref=sorted(bass)[int(.75*(len(bass)-1))]
    if ref<1e-6: return baseline,evidence
    bar=statistics.median(b-a for a,b in zip(grid,grid[1:]))
    if bar<=0: return baseline,evidence
    tol=min(.45,bar/4)
    points={}
    def add(t,label,source):
        if not math.isfinite(t): return
        i=min(range(len(grid)),key=lambda i:abs(grid[i]-t))
        if abs(grid[i]-t)<=tol:
            points.setdefault(i,[]).append((source,label))
    for c in raw: add(float(c['ms'])/1000,c['label'].upper(),'cue')
    for s in structure.get('segments',[]): add(float(s['start']),s['label'].lower(),'section')
    meter=meter_from_beats(structure.get('beats',[]),grid)
    slots={c['index']+1:min(range(len(grid)),key=lambda i:abs(grid[i]-c['ms']/1000)) for c in baseline}
    why=dict(evidence)
    start=slots.get(1,0); end=slots.get(8,len(grid)-1)
    outro=min([i for i,p in points.items() if i>len(grid)//2 and ('section','outro') in p]+[end])
    records=[]
    for i,p in sorted(points.items()):
        if not start+1<=i<min(outro,end-3) or i+4>len(bass): continue
        before=statistics.median(bass[max(0,i-2):i])
        after=statistics.median(bass[i:i+4])
        jump=(bass[i]-bass[i-1])/ref
        gain=(after-before)/ref
        structural=any(s=='section' for s,l in p)
        native=('cue','DROP') in p
        # Native label alone is insufficient; require sustained impact.
        strong=(native or structural) and after>=.78*ref and jump>=.12 and gain>=.15
        weak=after<=.68*ref and gain<=-.20
        records.append(dict(i=i,seconds=grid[i],sources=p,jump=jump,gain=gain,after=after/ref,drop=strong,breakdown=weak,phrase_distance=min(i-start,(i-start)%4,4-(i-start)%4)))
    for r in records:
        r['phrase_support']=phrase_evidence(points,start,r['i'])
    drops=[r for r in records if r['drop']]
    def put(slot,i,reason):
        slots[slot]=i; why[slot]=reason
    anchor=slots.get(3)
    first_cycle=drops
    if anchor is not None:
        cycle_end=min([slots[k] for k in (4,6,7,8) if k in slots and slots[k]>anchor]+[outro])
        # Even without a baseline breakdown, respect independently supported breaks.
        cycle_end=min([cycle_end]+[r['i'] for r in records if r['i']>anchor and r['breakdown']])
        first_cycle=[r for r in drops if anchor<=r['i']<=anchor+2 and r['i']<cycle_end]
        if not first_cycle:
            # A quieter first cycle is not evidence that the first drop is absent.
            why['_musical']={'estimated_beats_per_bar':meter,'candidates':records,'experimental':True,
                             'decision':'Retained baseline: no qualifying arrival in established first cycle'}
            return baseline,why
    if first_cycle:
        first=first_cycle[0]
        # Prefer a supported stronger arrival only in the established first cycle.
        nearby=[r for r in first_cycle if first['i']<=r['i']<=first['i']+2]
        first=max(nearby,key=lambda r:r['jump']+r['gain']+.15*int(any(s=='section' for s,l in r['sources'])))
        d1=first['i']
        # Keep established dependent cues unless positive evidence fills a missing slot.
        # A local first-drop adjustment does not invalidate an ordered later cycle.
        if 2 in slots and slots[2]>=d1:
            slots.pop(2); why.pop(2,None); why.pop('2',None)
        if anchor != d1:
            put(3,d1,'Whole-song structural/native candidate with sustained bass impact')
        def build(lo,hi,slot):
            if slot in slots: return
            choices=[r for r in records if lo<r['i']<hi and hi-r['i']<=16 and (('cue','BUILD') in r['sources'] or (r['after']<.78 and any(s=='section' for s,l in r['sources']) and r['gain']>=.05))]
            if choices:
                r=max(choices,key=lambda r:(('cue','BUILD') in r['sources'],r['i']))
                put(slot,r['i'],'Model-backed buildup before sustained impact; heuristic')
        build(start,d1,2)
        breaks=[r for r in records if r['i']>=d1+4 and r['breakdown'] and r['i']<slots.get(5,slots.get(6,slots.get(7,end)))]
        if 4 not in slots and breaks:
            put(4,breaks[0]['i'],'Structural/native boundary with sustained bass reduction')
        if 4 in slots:
            br=slots[4]
            later=[r for r in drops if max(br+2,slots.get(5,br)+1)<=r['i']<slots.get(7,end)]
            if later and 6 not in slots:
                first_later=later[0]['i']
                local=[r for r in later if r['i']<=first_later+2]
                for r in local: r['repeat_bass_similarity']=repetition_similarity(bass,d1,r['i'])
                d2=max(local,key=lambda r:r['jump']+r['gain']+.2*r['repeat_bass_similarity']+.05*min(3,r['phrase_support']['4']))['i']
                put(6,d2,'Sustained impact after distinct breakdown; relative phrase and bass-pattern evidence')
            if 6 in slots: build(br,slots[6],5)
        if slots.get(7,end)<=max(v for k,v in slots.items() if k<7):
            slots.pop(7,None); why.pop(7,None)
    if any(a>=b for a,b in zip([v for k,v in sorted(slots.items())],[v for k,v in sorted(slots.items())][1:])):
        return baseline,evidence
    why['_musical']={'estimated_beats_per_bar':meter,'candidates':records,'experimental':True,'phrase_phase_reference':'first mix-in downbeat; not verified phrase origin'}
    return [dict(index=k-1,ms=round(grid[v]*1000),label=NAMES[k-1],color=COLORS[k-1]) for k,v in sorted(slots.items())],why

"""Experimental genre-independent rhythmic transition refinement."""
import math
import statistics
from .refine import NAMES, COLORS

def measure_rhythm(path, grid):
    """Measure low/high onset patterns over 16 relative subdivisions per bar."""
    import numpy as np
    import soundfile as sf
    rows=[]
    with sf.SoundFile(str(path)) as stream:
        rate=stream.samplerate
        n=1024
        hop=256
        freq=np.fft.rfftfreq(n,1/rate)
        window=np.hanning(n)
        for start,end in zip(grid,grid[1:]):
            left=max(0,min(len(stream),round(start*rate)))
            right=max(left,min(len(stream),round(end*rate)))
            stream.seek(left)
            block=stream.read(right-left,dtype='float32',always_2d=True)
            if len(block)<n:
                rows.append([0.]*34); continue
            power=[]
            for offset in range(0,len(block)-n+1,hop):
                spec=np.abs(np.fft.rfft(block[offset:offset+n]*window[:,None],axis=0))**2
                power.append([np.sqrt(np.mean(spec[(freq>=lo)&(freq<hi)].sum(axis=0))) for lo,hi in ((40,180),(1800,10000))])
            power=np.asarray(power)
            onset=np.maximum(np.diff(power,axis=0,prepend=power[:1]),0)
            pattern=np.zeros((2,16))
            for j,v in enumerate(onset):
                phase=min(15,int(16*(j*hop+n/2)/len(block)))
                pattern[:,phase]+=v
            strength=pattern.sum(axis=1)/max(1,len(power))
            pattern/=np.maximum(pattern.sum(axis=1,keepdims=True),1e-12)
            rows.append([*strength.tolist(),*pattern.flatten().tolist()])
    return rows

def select_groove(raw, structure, grid, features, rhythm, baseline, evidence):
    """Search the entire usable track for corroborated changes, not loudness peaks.

    Preserve established arrivals unless a local explicit buildup contradicts
    them. Fill missing pads only from supported boundaries and ordered cycles.
    """
    n=len(grid)-1
    if n<12 or len(features)!=n or len(rhythm)!=n: return baseline,evidence
    if any(len(r)!=22 or any(not math.isfinite(v) or v<0 for v in r) for r in features): return baseline,evidence
    if any(len(r)!=34 or any(not math.isfinite(v) or v<0 for v in r) for r in rhythm): return baseline,evidence
    if any(not math.isfinite(t) for t in grid) or any(b<=a for a,b in zip(grid,grid[1:])): return baseline,evidence
    ref=sorted(r[0] for r in features)[int(.75*(n-1))]
    strengths=[sorted(r[k] for r in rhythm)[int(.75*(n-1))] for k in range(2)]
    active=[k for k in range(2) if strengths[k]>1e-8]
    if ref<=1e-6 or not active: return baseline,evidence
    bar=statistics.median(b-a for a,b in zip(grid,grid[1:]))
    points={}
    def add(t,kind,label):
        if not math.isfinite(t): return
        i=min(range(len(grid)),key=lambda j:abs(grid[j]-t))
        if abs(grid[i]-t)<=min(.45,bar/4): points.setdefault(i,set()).add((kind,label))
    for c in raw: add(float(c['ms'])/1000,'cue',str(c['label']).upper())
    for s in structure.get('segments',[]): add(float(s['start']),'section',str(s['label']).lower())
    def avg(rows,a,b):
        return [statistics.mean(v) for v in zip(*rows[a:b])]
    def pattern_distance(a,b):
        return statistics.mean(.5*sum(abs(a[2+k*16+j]-b[2+k*16+j]) for j in range(16)) for k in active)
    def spectral_distance(a,b):
        return .5*sum(abs(x-y) for x,y in zip(a[2:10],b[2:10]))+.25*sum(abs(x-y) for x,y in zip(a[10:],b[10:]))
    records={}
    for i,sources in sorted(points.items()):
        if i<2 or i+4>n: continue
        pre=avg(features,i-2,i); post=avg(features,i,i+4)
        rp=avg(rhythm,i-2,i); ra=avg(rhythm,i,i+4)
        novelty=spectral_distance(pre,post)
        change=pattern_distance(rp,ra)
        stability=pattern_distance(avg(rhythm,i,i+2),avg(rhythm,i+2,i+4))
        gain=(post[0]-pre[0])/ref
        pulse=statistics.mean((ra[k]-rp[k])/strengths[k] for k in active)
        corroborated=any(k=='cue' for k,l in sources) and any(k=='section' for k,l in sources)
        chorus=('section','chorus') in sources
        native=('cue','DROP') in sources
        conflict=any(('cue',l) in sources for l in ('BUILD','BREAK','BREAKDOWN','OUTRO')) or any(('section',l) in sources for l in ('bridge','outro','intro'))
        # A single model can support a candidate only with independent rhythmic
        # AND arrangement novelty. CUT alone cannot imply a musical arrival.
        arrival=(chorus or native) and not conflict and post[0]>=.55*ref and gain>=-.12 and pulse>=-.12 and stability<=.22 and change>=.22 and novelty>=.12
        reduction=(gain<=-.10 or pulse<=-.25) and pulse<=.05 and change>=.15 and stability<=.30
        phase=sum(1 for j in points if j!=i and abs(j-i)>=4 and (j-i)%4==0)
        records[i]=dict(bar=i,seconds=grid[i],sources=sorted(sources),arrival=arrival,reduction=reduction,novelty=novelty,pattern_change=change,pattern_stability=stability,gain=gain,pulse_change=pulse,corroborated=corroborated,phase_support=phase)
    original={c['index']+1:c for c in baseline}
    if not original: return baseline,evidence
    slots={k:min(range(len(grid)),key=lambda j:abs(grid[j]-c['ms']/1000)) for k,c in original.items()}
    why=dict(evidence); changes={}
    def put(k,i,reason):
        if any(v>=i for s,v in slots.items() if s<k) or any(v<=i for s,v in slots.items() if s>k): return False
        slots[k]=i; why[k]=reason
        changes[k]=dict(seconds=grid[i],reason=reason,confidence='heuristic-supported')
        return True
    def score(i):
        r=records[i]
        return r['pattern_change']+r['novelty']+.12*r['corroborated']+.025*min(4,r['phase_support'])
    def earliest(options):
        first=min(options)
        return max((i for i in options if i<=first+1),key=lambda i:(score(i),-i))
    end=slots.get(8,n)
    outro=min([i for i,r in records.items() if i>=n//2 and ('section','outro') in r['sources']]+[slots.get(7,end)])
    arrivals=[i for i,r in records.items() if r['arrival'] and slots.get(1,0)+2<=i<outro and end-i>=4]
    if 3 not in slots:
        options=[i for i in arrivals if i<min([v for k,v in slots.items() if k>3]+[outro])]
        if options: put(3,earliest(options),'Rhythmic-pattern and arrangement-supported main arrival')
    for slot,build in ((3,2),(6,5)):
        if slot not in slots: continue
        old=slots[slot]; r=records.get(old)
        if not r or r['arrival'] or ('cue','BUILD') not in r['sources']: continue
        boundary=min([i for i,p in points.items() if i>old and (('section','bridge') in p and any(('cue',l) in p for l in ('BREAK','BREAKDOWN','CUT')) or any(('cue',l) in p for l in ('BREAK','BREAKDOWN')) and any(k=='section' for k,l in p))]+[v for k,v in slots.items() if k>slot]+[outro])
        options=[i for i in arrivals if old<i<=old+4 and i<boundary]
        if options and put(slot,earliest(options),'Local groove arrival after explicit buildup'):
            if build not in slots: put(build,old,'Explicit buildup before groove arrival')
    if 3 in slots:
        # Second arrival requires a real reduction, or an explicit buildup
        # followed by a distinct groove return. No mandatory silent breakdown.
        for i in arrivals:
            if i<slots[3]+4 or (6 in slots and i!=slots[6]): continue
            if i>=slots.get(7,end): continue
            breaks=[j for j,r in records.items() if slots[3]+2<=j<=i-2 and r['reduction'] and (('cue','BREAK') in r['sources'] or ('cue','BREAKDOWN') in r['sources'] or ('section','bridge') in r['sources'])]
            builds=[j for j,r in records.items() if slots[3]+2<=j<=i-1 and ('cue','BUILD') in r['sources'] and not r['arrival']]
            if 4 in slots: breaks=[j for j in breaks if j==slots[4]]
            if 5 in slots: builds=[j for j in builds if j==slots[5]]
            if 4 in slots and slots[4]>=i or 5 in slots and slots[5]>=i: continue
            if not breaks and not builds: continue
            if 6 not in slots and not put(6,i,'Distinct groove return after supported break or buildup'): continue
            if 4 not in slots and breaks: put(4,breaks[0],'Supported rhythmic reduction between arrivals')
            if 5 not in slots and builds:
                options=[j for j in builds if j>slots.get(4,slots[3])]
                if options: put(5,options[0],'Explicit buildup leading to the next groove')
            break
    for slot,lo,hi in ((2,1,3),(5,4,6)):
        if slot in slots or hi not in slots or lo not in slots: continue
        target=slots[hi]
        if target not in arrivals: continue
        options=[j for j,r in records.items() if slots[lo]<j<target and target-j<=16 and ('cue','BUILD') in r['sources']]
        if options: put(slot,options[0],'Explicit preparation before supported groove arrival')
    why['_groove']={'experimental':True,'subdivisions_per_bar':16,'candidates':list(records.values()),'changes':changes,'scope':'whole track; no genre or BPM classification'}
    result=[dict(index=k-1,ms=round(grid[i]*1000),label=NAMES[k-1],color=COLORS[k-1]) if k in changes else original[k] for k,i in sorted(slots.items())]
    if any(a['ms']>=b['ms'] for a,b in zip(result,result[1:])): return baseline,evidence
    return result,why

"""Experimental arrangement-aware refinement; no genre labels or new models."""
import math
import statistics
from .refine import NAMES, COLORS

def measure_arrangement(path, grid):
    """Per-bar subframe spectral shape, pitch-class proxy and onset activity."""
    import numpy as np
    import soundfile as sf
    rows=[]
    with sf.SoundFile(str(path)) as stream:
        rate=stream.samplerate
        n=2048
        hop=512
        freq=np.fft.rfftfreq(n,1/rate)
        window=np.hanning(n)
        edges=[40,100,200,400,800,1600,3200,6400,12000]
        pitch=np.zeros(len(freq),dtype=int)
        valid=(freq>=80)&(freq<=2000)
        pitch[valid]=np.rint(69+12*np.log2(freq[valid]/440)).astype(int)%12
        for start,end in zip(grid,grid[1:]):
            left=max(0,min(len(stream),round(start*rate)))
            right=max(left,min(len(stream),round(end*rate)))
            stream.seek(left)
            block=stream.read(right-left,dtype='float32',always_2d=True)
            if len(block)<n:
                rows.append([0.]*22); continue
            spectra=[]
            for offset in range(0,len(block)-n+1,hop):
                spectra.append(np.mean(np.abs(np.fft.rfft(block[offset:offset+n]*window[:,None],axis=0))**2,axis=1))
            power=np.asarray(spectra)
            avg=power.mean(axis=0)
            shape=np.array([avg[(freq>=lo)&(freq<hi)].sum() for lo,hi in zip(edges,edges[1:])])
            shape=shape/max(shape.sum(),1e-12)
            chroma=np.array([avg[valid&(pitch==k)].sum() for k in range(12)])
            chroma=chroma/max(chroma.sum(),1e-12)
            mag=np.sqrt(power)
            mag=mag/np.maximum(mag.sum(axis=1,keepdims=True),1e-12)
            flux=np.maximum(np.diff(mag,axis=0),0).sum(axis=1)
            activity=float(np.mean(flux)) if len(flux) else 0.
            # Energy is absolute only within the same track.
            rms=float(np.sqrt(np.mean(block**2)))
            rows.append([rms,activity,*shape.tolist(),*chroma.tolist()])
    return rows

def adapt(raw, structure, grid, features, baseline, evidence):
    """Use corroborated arrangement changes for music without sharp bass drops.

    Existing high-impact results remain intact unless a supported buildup
    leads to a distinct later arrival in the same local cycle.
    """
    if len(grid)<13 or len(features)!=len(grid)-1 or any(len(r)!=22 or any(not math.isfinite(v) or v<0 for v in r) for r in features):
        return baseline,evidence
    energy=sorted(r[0] for r in features)
    reference=energy[int(.75*(len(energy)-1))]
    if reference<1e-6: return baseline,evidence
    activity_ref=sorted(r[1] for r in features)[int(.75*(len(energy)-1))]
    if activity_ref<1e-6: return baseline,evidence
    # Track-specific contrast, not a genre classifier.
    contrast=(energy[int(.90*(len(energy)-1))]-energy[int(.20*(len(energy)-1))])/reference
    bar=statistics.median(b-a for a,b in zip(grid,grid[1:]))
    if bar<=0: return baseline,evidence
    points={}
    def add(t,kind,label):
        if not math.isfinite(t): return
        i=min(range(len(grid)),key=lambda j:abs(grid[j]-t))
        if abs(grid[i]-t)<=min(.45,bar/4): points.setdefault(i,set()).add((kind,label))
    for c in raw: add(float(c['ms'])/1000,'cue',str(c['label']).upper())
    for s in structure.get('segments',[]): add(float(s['start']),'section',str(s['label']).lower())
    def mean(a,b):
        return [statistics.mean(r[k] for r in features[a:b]) for k in range(22)]
    def distance(a,b):
        return .5*sum(abs(x-y) for x,y in zip(a[2:10],b[2:10]))+.25*sum(abs(x-y) for x,y in zip(a[10:],b[10:]))
    records={}
    for i,sources in sorted(points.items()):
        if i<4 or i+4>len(features): continue
        before=mean(i-4,i); after=mean(i,i+4)
        novelty=distance(before,after)
        stable=distance(mean(i,i+2),mean(i+2,i+4))<=max(.15,novelty*.8)
        gain=(after[0]-before[0])/reference
        rhythm=(after[1]-before[1])/activity_ref
        chorus=('section','chorus') in sources
        native=('cue','DROP') in sources
        conflict=any(('cue',l) in sources for l in ('BUILD','BREAK','BREAKDOWN')) or any(('section',l) in sources for l in ('bridge','outro'))
        records[i]=dict(bar=i,seconds=grid[i],sources=sorted(sources),novelty=novelty,stable=stable,gain=gain,rhythm=rhythm,
                        arrival=chorus and native and not conflict and stable and novelty>=.16 and after[0]>=.65*reference and gain>=-.10 and rhythm>=-.10,
                        reduction=stable and gain<=-.08 and rhythm<=-.18,
                        profile=after)
    # Repeated chorus evidence may strengthen a candidate but never alone
    # authorize a second drop without an intervening distinct section.
    for i,r in records.items():
        peers=[j for j,q in records.items() if abs(j-i)>=8 and ('section','chorus') in q['sources'] and distance(r['profile'],q['profile'])<=.12]
        r['repeated_chorus']=peers
    slots={c['index']+1:min(range(len(grid)),key=lambda j:abs(grid[j]-c['ms']/1000)) for c in baseline}
    if not slots: return baseline,evidence
    original={c['index']+1:c for c in baseline}
    why=dict(evidence); changed={}
    def put(slot,i,reason,confidence):
        if any(v>=i for k,v in slots.items() if k<slot) or any(v<=i for k,v in slots.items() if k>slot): return False
        slots[slot]=i; changed[slot]=dict(seconds=grid[i],reason=reason,confidence=confidence)
        why[slot]=reason
        return True
    # Only apply relaxed arrangement rules in tracks with relatively
    # continuous energy. Strong EDM dynamics keep the existing selector.
    if contrast<=.65:
        arrivals=[i for i,r in records.items() if r['arrival']]
        if 3 not in slots:
            eligible=[i for i in arrivals if slots.get(1,0)+2<=i<slots.get(4,slots.get(6,slots.get(7,slots.get(8,len(grid)-1))))]
            if eligible: put(3,eligible[0],'Corroborated main groove/chorus arrival without a sharp energy jump','moderate')
        # Correct a mislabeled local pre-drop buildup, not a later cycle.
        for slot,build in ((3,2),(6,5)):
            if slot not in slots: continue
            anchor=slots[slot]; old=records.get(anchor)
            if not old or old['arrival'] or ('cue','BUILD') not in old['sources']: continue
            boundary=min([i for i,p in points.items() if i>anchor and (('section','bridge') in p and any(('cue',l) in p for l in ('BREAK','BREAKDOWN','CUT')) or any(('cue',l) in p for l in ('BREAK','BREAKDOWN')) and any(k=='section' for k,l in p))]+[slots.get(slot+1,slots.get(8,len(grid)-1))])
            nearby=[i for i in arrivals if anchor<i<=anchor+4 and i<boundary]
            if nearby and put(slot,nearby[0],'Local corroborated arrival after explicit buildup','moderate'):
                if build not in slots: put(build,anchor,'Explicit buildup before corrected arrival','moderate')
        # Fill a missing second cycle only after supported rhythmic reduction.
        if 3 in slots and 6 not in slots:
            for i in arrivals:
                if i<slots[3]+8 or i>=slots.get(7,slots.get(8,len(grid)-1)): continue
                breaks=[j for j,r in records.items() if slots[3]+4<=j<=i-2 and r['reduction'] and (('section','bridge') in r['sources'] or ('cue','BREAK') in r['sources'] or ('cue','BREAKDOWN') in r['sources'])]
                if 4 in slots: breaks=[j for j in breaks if j==slots[4]]
                if breaks and (4 in slots or put(4,breaks[0],'Distinct rhythmic/arrangement reduction before next chorus','moderate')):
                    put(6,i,'Separate corroborated chorus arrival after rhythmic reduction','moderate'); break
        # Explicit or model-supported gradual layering, measured over the
        # approach rather than requiring a bass jump at its first bar.
        for slot,lo,hi in ((2,1,3),(5,4,6)):
            if slot in slots or lo not in slots or hi not in slots: continue
            target=slots[hi]
            if target not in records or not records[target]['arrival']: continue
            choices=[]
            for i,r in records.items():
                if not slots[lo]<i<=target-2 or target-i>16: continue
                explicit=('cue','BUILD') in r['sources']
                structural=any(k=='section' and l in ('verse','bridge') for k,l in r['sources'])
                first=mean(i,i+2); last=mean(target-2,target)
                rises=(last[1]-first[1])/activity_ref>=.15 and (last[0]-first[0])/reference>=.04
                if explicit or (structural and rises): choices.append((explicit,i))
            if choices:
                _,i=max(choices,key=lambda x:(x[0],-x[1]))
                put(slot,i,'Model-supported preparation with gradual layering evidence','moderate')
    why['_arrangement']={'experimental':True,'energy_contrast':contrast,'interpretation':'continuous-energy' if contrast<=.65 else 'high-contrast','candidates':list(records.values()),'changes':changed}
    result=[dict(index=k-1,ms=round(grid[i]*1000),label=NAMES[k-1],color=COLORS[k-1]) if k in changed else original[k] for k,i in sorted(slots.items())]
    if any(a['ms']>=b['ms'] for a,b in zip(result,result[1:])): return baseline,evidence
    return result,why

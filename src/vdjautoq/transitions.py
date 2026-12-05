"""Experimental multi-band evidence for model-supported DJ cue positions."""
import math
import statistics
from .refine import NAMES, COLORS


def measure_bands(path, grid):
    """Bar-level RMS bands; use independent channel power, not mono cancellation."""
    import numpy as np
    import soundfile as sf
    values=[]
    with sf.SoundFile(str(path)) as stream:
        rate=stream.samplerate
        for start,end in zip(grid,grid[1:]):
            left=max(0,min(len(stream),round(start*rate)))
            right=max(left,min(len(stream),round(end*rate)))
            stream.seek(left)
            block=stream.read(right-left,dtype='float32',always_2d=True)
            n=len(block)
            if n<32:
                values.append([0.,0.,0.]); continue
            window=np.hanning(n)
            power=np.abs(np.fft.rfft(block*window[:,None],axis=0))**2
            scale=2/(n*np.sum(window**2))
            bands=[]
            for low,high in ((35,150),(150,2000),(2000,8000)):
                lo=math.ceil(low*n/rate)
                hi=min(len(power),math.ceil(high*n/rate))
                bands.append(float(np.sqrt(np.mean(np.sum(power[lo:hi],axis=0))*scale)))
            values.append(bands)
    return values


def improve(raw, structure, grid, bands, baseline, evidence):
    """Adjust only supported local arrivals and fill missing supported sections.

    Never promote a louder later cycle to Drop 1, invent a bar without model
    support, or force an eight-cue result. Existing coherent cues are preferred.
    """
    if len(grid)<9 or len(bands)!=len(grid)-1 or any(len(row)!=3 or any(not math.isfinite(v) or v<0 for v in row) for row in bands):
        return baseline,evidence
    refs=[sorted(row[k] for row in bands)[int(.75*(len(bands)-1))] for k in range(3)]
    if refs[0]<1e-6 or refs[1]<1e-6: return baseline,evidence
    active=[k for k,v in enumerate(refs) if v>=1e-6]
    norm=[[row[k]/refs[k] if k in active else 0. for k in range(3)] for row in bands]
    bar=statistics.median(b-a for a,b in zip(grid,grid[1:]))
    if bar<=0: return baseline,evidence
    tol=min(.45,bar/4)
    points={}
    def add(t,label,kind):
        if not math.isfinite(t): return
        i=min(range(len(grid)),key=lambda j:abs(grid[j]-t))
        if abs(grid[i]-t)<=tol: points.setdefault(i,set()).add((kind,label))
    for c in raw: add(float(c['ms'])/1000,str(c['label']).upper(),'cue')
    for s in structure.get('segments',[]): add(float(s['start']),str(s['label']).lower(),'section')
    slots={c['index']+1:min(range(len(grid)),key=lambda j:abs(grid[j]-c['ms']/1000)) for c in baseline}
    if not slots or 3 not in slots: return baseline,evidence
    why=dict(evidence); changes=[]
    records={}
    for i,sources in sorted(points.items()):
        if i<2 or i+4>len(norm): continue
        before=[statistics.median(row[k] for row in norm[i-2:i]) for k in range(3)]
        after=[statistics.median(row[k] for row in norm[i:i+4]) for k in range(3)]
        gain=[after[k]-before[k] for k in range(3)]
        jump=[norm[i][k]-norm[i-1][k] for k in range(3)]
        drop_support=('cue','DROP') in sources or ('section','chorus') in sources
        conflicting=any(('cue',label) in sources for label in ('BREAK','BREAKDOWN','BUILD')) or any(('section',label) in sources for label in ('bridge','outro'))
        arrival=drop_support and not conflicting and after[0]>=.65 and jump[0]>=.12 and gain[0]>=.15 and any(gain[k]>=.12 for k in active if k!=0)
        reduction=gain[0]<=-.20 and after[0]<=.70 and any(gain[k]<=-.12 for k in active if k!=0)
        records[i]=dict(bar=i,seconds=grid[i],sources=sorted(sources),gain=gain,jump=jump,after=after,arrival=arrival,reduction=reduction)
    def put(slot,i,reason):
        if any(v>=i for k,v in slots.items() if k<slot) or any(v<=i for k,v in slots.items() if k>slot): return
        slots[slot]=i; why[slot]=reason
        changes.append(dict(slot=slot,seconds=grid[i],reason=reason))
    # A weak pre-drop entry may move at most one bar later, and only to a
    # corroborated chorus arrival. Keep already supported first downbeats.
    for slot in (3,6):
        if slot not in slots: continue
        anchor=slots[slot]
        old=records.get(anchor)
        if not old or old['arrival']: continue
        next_record=records.get(anchor+1)
        if not next_record or not next_record['arrival']: continue
        if ('section','chorus') not in next_record['sources']: continue
        if old['after'][0]>=.83 or next_record['gain'][0]<old['gain'][0]+.15: continue
        if any(('cue',label) in old['sources'] for label in ('BREAK','BREAKDOWN')): continue
        put(slot,anchor+1,'Corroborated next-bar chorus arrival with sustained low and mid/high-band impact')
    # Fill missing breakdown only when a later arrival corroborates a distinct cycle.
    if 4 not in slots and 6 in slots:
        options=[i for i,r in records.items() if slots[3]+4<=i<=slots[6]-2 and r['reduction'] and (('section','bridge') in r['sources'] or ('cue','BREAK') in r['sources'] or ('cue','BREAKDOWN') in r['sources'])]
        if options: put(4,options[0],'Model-supported breakdown with sustained multi-band reduction')
    # Explicit buildup predictions may fill missing slots if they lead into
    # a stronger drop; do not turn a second chorus into a buildup by default.
    for slot,lo,hi in ((2,1,3),(5,4,6)):
        if slot in slots or hi not in slots or lo not in slots: continue
        drop=records.get(slots[hi])
        if not drop or not drop['arrival']: continue
        options=[i for i,r in records.items() if slots[lo]<i<slots[hi] and 1<=slots[hi]-i<=16 and ('cue','BUILD') in r['sources'] and r['after'][0]<drop['after'][0]*.9]
        if options:
            i=max(options,key=lambda j:(any(k=='section' for k,l in records[j]['sources']),-min((slots[hi]-j)%4,4-(slots[hi]-j)%4),-j))
            put(slot,i,'Explicit buildup prediction before a stronger multi-band arrival')
    # A missing mix-out may use a real outro boundary with sustained lower
    # energy; never label a short final chorus as an outro.
    if 7 not in slots and 8 in slots:
        last=max(v for k,v in slots.items() if k<7)
        options=[i for i,r in records.items() if i>last and i>=len(grid)//2 and slots[8]-i>=4 and ('section','outro') in r['sources'] and r['reduction']]
        if options: put(7,options[0],'Structural outro with sustained multi-band reduction')
    why['_multiband']={'experimental':True,'references':refs,'candidates':list(records.values()),'changes':changes}
    # Preserve exact baseline timestamps for unchanged slots.
    original={c['index']+1:c for c in baseline}
    changed={c['slot'] for c in changes}
    result=[dict(index=k-1,ms=round(grid[i]*1000),label=NAMES[k-1],color=COLORS[k-1]) if k in changed else original[k] for k,i in sorted(slots.items())]
    if any(a['ms']>=b['ms'] for a,b in zip(result,result[1:])): return baseline,evidence
    return result,why

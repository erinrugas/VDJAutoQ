"""Experimental whole-track discovery from cached bar features, not a trained classifier."""
import math
import statistics
from .refine import NAMES, COLORS

def discover(raw, structure, grid, features, rhythm, bands, baseline, evidence):
    n=len(grid)-1
    why=dict(evidence)
    report=dict(experimental=True,method='all-downbeat discovery v4',changes={},candidates=[])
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
        # A single transient cannot qualify as a sustained arrival.
        pre_level=statistics.mean(energy[i-2:i])
        sustained=sum(v>=pre_level+.08*ref for v in energy[i:i+4])>=3
        impact=sustained and r['gain']>=.12 and (r['pulse']>=.10 or sum(v>=.12 for v in r['band_gain'])>=2)
        r['sustained_impact']=sustained
        groove=r['shift']>=.14 and r['novelty']>=.10 and r['pulse']>=-.08 and r['gain']>=-.08
        r['arrival']=bool(not conflict and r['level']>=.55 and r['stability']<=.35 and r['score']>=threshold*(.8 if supported else 1) and r['local']>=local_floor and (peak or supported) and (impact or groove))
        r['breakdown']=bool(r['gain']<=-.10 and (r['pulse']<=-.12 or sum(v<=-.12 for v in r['band_gain'])>=2) and r['local']>=local_floor and r['score']>=threshold*.75 and (peak or bool(sources)))
        # A groove switch can mark a new arrival without a large RMS rise.
        # Require independent spectral and rhythmic evidence, a local peak,
        # and a stable four-bar destination; never relax a conflicting label.
        subtle=not conflict and r['level']>=.65 and r['gain']>=-.12 and r['pulse']>=-.15 and r['shift']>=.10 and r['novelty']>=.08 and r['stability']<=.25 and r['local']>=local_floor and peak and r['score']>=max(.18,threshold*.65)
        # Continuous grooves may change instrumentation while retaining
        # pulse and volume. Require a corroborated boundary and persistent
        # destination, rather than lowering every arrival threshold.
        before=avg(features,i-2,i)
        after=avg(features,i,i+4)
        persistent=sum(spectral(before,features[j])>=.07 for j in range(i,i+4))>=3
        arrangement_stable=spectral(avg(features,i,i+2),avg(features,i+2,i+4))<=.12
        relative=not conflict and supported and persistent and arrangement_stable and r['level']>=.55 and r['gain']>=-.12 and r['pulse']>=-.15 and r['novelty']>=.09 and r['local']>=max(.045,local_floor*.65) and (r['shift']>=.06 or sum(v>=.08 for v in r['band_gain'])>=1)
        r['relative_arrival']=bool(relative)
        r['arrival']=bool(r['arrival'] or subtle or relative)
        r['rejections']=[name for name,failed in (
            ('conflicting model labels',conflict),
            ('low destination energy',r['level']<.55),
            ('unstable rhythmic destination',r['stability']>.35),
            ('weak local boundary',r['local']<local_floor),
            ('below adaptive score',r['score']<threshold),
            ('no sustained impact',not impact),
            ('no groove change',not groove),
            ('no persistent corroborated arrangement',not relative)
        ) if failed] if not r['arrival'] else []
        r['subtle_arrival']=bool(subtle)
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
    def phrase_arrival(i):
        r=records[i]
        src=set(map(tuple,r['sources']))
        return ('section','chorus') in src and r['phase_support']['8']>=2 and r['arrival']
    def groove_return(first,second):
        # Require two phrase-supported arrivals with a sustained intervening
        # arrangement distinct from BOTH destinations. Constant repeated
        # chorus labels alone cannot authorize another drop.
        if second-first<16 or not phrase_arrival(first) or not phrase_arrival(second):
            return False
        a=avg(features,first,first+4); b=avg(features,second,second+4)
        ar=avg(rhythm,first,first+4); br=avg(rhythm,second,second+4)
        for j in range(first+4,second-3):
            if j+4>second: break
            m=avg(features,j,j+4); mr=avg(rhythm,j,j+4)
            if min(spectral(a,m),spectral(b,m))>=.08 and min(pattern(ar,mr),pattern(br,mr))>=.06:
                if sum(spectral(a,features[k])>=.06 and spectral(b,features[k])>=.06 for k in range(j,j+4))>=3:
                    return True
        return False
    build_cache={}
    def build_between(lo,hi):
        if (lo,hi) in build_cache: return build_cache[lo,hi]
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
            if any(('cue',l) in src for l in ('DROP','BREAK','BREAKDOWN','OUTRO')) or ('section','outro') in src: continue
            # A gradual rise must start below the eventual arrival; avoid
            # labeling a fully established groove as a buildup.
            layering=spectral(pre,late)>=.10 and pulse>=.08 and growth>=-.04
            # Compare successive preparation windows. A gradual ramp can
            # start on a quiet phrase boundary without a sharp local peak.
            middle=avg(features,(i+hi)//2,min(hi,(i+hi)//2+2))
            ramp=hi-i>=4 and growth>=.09 and pulse>=.06 and pre[0]<=middle[0]<=late[0] and (i in points or (hi-i)%4==0)
            if (explicit or (((growth>=.06 and pulse>=.06 or layering) and r['local']>=local_floor*.6) or ramp)) and (pre[0]<avg(features,hi,hi+4)[0]*.97 or layering):
                candidates.append((i, .25*explicit+growth+.35*pulse+.03*min(3,r['phase_support']['4'])))
        result=max(candidates,key=lambda x:(x[1],-x[0]))[0] if candidates else None
        build_cache[lo,hi]=result
        return result
    def cycles(first):
        options=[]
        for second in arrivals:
            if second<first+8: continue
            # A real breakdown must persist before the next arrival.
            breaks=[]
            for i,r in records.items():
                if not first+4<=i<=second-4 or not r['breakdown']: continue
                before=avg(features,i-2,i)
                quiet=avg(features,i,i+4)
                if quiet[0]<=before[0]*.94: breaks.append(i)
                elif r['pulse']<=-.20: breaks.append(i)
            for br in breaks:
                build=build_between(br,second)
                options.append((quality(second)+.5*quality(br)+.08*(build is not None),br,build,second))
            # A mashup can have a separate groove return after a buildup
            # without a quiet breakdown. Require a measured preparation and
            # distinguish the destination from the preceding full groove.
            build=build_between(first+3,second)
            if build is not None and second-build>=2:
                options.append((quality(second)+.15, None,build,second))
            if groove_return(first,second):
                options.append((quality(second)+.12,None,build,second))
        return options
    old=slots.get(3)
    earlier=[i for i in arrivals if old is None or i<=old-4]
    # Protect a credible existing first arrival. Only reconsider when it
    # lacks evidence or is demonstrably preceded by a full separate cycle.
    chosen=old
    if earlier:
        phased=[i for i in earlier if phrase_arrival(i)]
        candidate=first_peak(phased or earlier)
        old_supported=old in records and records[old]['arrival']
        prior_cycle=any(c[3]<=old+1 for c in cycles(candidate)) if old is not None else True
        if old is None or not old_supported or (old>start+(end-start)*.55 and prior_cycle):
            chosen=candidate
    report['first_arrival_selection']={'baseline_bar':old,'earlier_candidates':earlier,'phrase_supported_earlier':[i for i in earlier if phrase_arrival(i)],'chosen_bar':chosen}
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
    # Reconsider a short or poorly supported established second cycle as
    # a unit, not a set of immutable individual pads.
    current_br=proposal.get(4)
    current_second=proposal.get(6)
    weak_cycle=current_second is not None and (
        current_second-chosen<8 or
        current_br is not None and current_second-current_br<4 or
        current_second not in records or not records[current_second]['arrival'])
    def compatible(c):
        _,br,b,second=c
        return ((4 not in proposal or br==proposal[4]) and
                (6 not in proposal or second==proposal[6]) and
                (5 not in proposal or (br if br is not None else chosen)<proposal[5]<second))
    matching=[c for c in options if compatible(c)]
    ranked=sorted(options,key=lambda c:(-c[0],c[3],c[1] if c[1] is not None else n))
    report['cycle_options']=[dict(score=sc,breakdown=br,build=b,drop2=d,kind='breakdown' if br is not None else 'preparation' if b is not None else 'distinct groove') for sc,br,b,d in ranked[:20]]
    if weak_cycle and ranked:
        # Do not replace a legitimate quiet first cycle just to spread cues.
        alternatives=[c for c in ranked if c[3]>=current_second+4 and c[1] is not None]
        if alternatives:
            best=alternatives[0]
            old_score=quality(current_second) if current_second in records else 0.
            if best[0]>=old_score+.15:
                for k in (4,5,6): proposal.pop(k,None)
                matching=[best]
    if matching:
        _,br,b,second=max(matching,key=lambda c:(c[0],-c[3],-(c[1] if c[1] is not None else n)))
        if br is not None: proposal.setdefault(4,br)
        proposal.setdefault(6,second)
        if b is not None: proposal.setdefault(5,b)
    # Recover missing preparation independently of the chosen cycle tuple.
    for slot,lo,hi in ((2,1,3),(5,4,6)):
        if slot in proposal or hi not in proposal: continue
        lower=proposal.get(lo,proposal.get(3,start))
        b=build_between(lower,proposal[hi])
        if b is not None: proposal[slot]=b
    if 7 not in proposal:
        last=max(v for k,v in proposal.items() if k<7)
        def exit_supported(i):
            r=records[i]
            if i<=last or i<n//2 or end-i<4: return False
            before=avg(features,i-2,i)[0]
            tail=energy[i:end]
            if not tail or before<=1e-6: return False
            # Reject any sustained return to the pre-exit full groove,
            # even if the average tail is quiet and no discrete arrival exists.
            recovery=any(statistics.mean(tail[j:j+4])>=before*.95 for j in range(4,len(tail)-3))
            if recovery or statistics.mean(tail[-4:])>=before*.95 or any(j>i for j in arrivals): return False
            labeled=('section','outro') in set(map(tuple,r['sources']))
            simplified=r['breakdown'] or (r['gain']<=-.08 and r['pulse']<=.05 and r['novelty']>=.08 and r['local']>=local_floor)
            return simplified and (labeled or (i>=int(.70*n) and statistics.mean(tail)<=before*.90))
        outs=[i for i in records if exit_supported(i)]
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

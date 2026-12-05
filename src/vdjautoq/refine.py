"""Structure-aware refinement of pretrained cue candidates.

Bass is supporting evidence only; it cannot create an arbitrary cue time.
The selector remains a heuristic, not a trained classifier.
"""
import math
import statistics

NAMES = ['Mix In', 'Build', 'Drop 1', 'Breakdown', 'Build 2', 'Drop 2', 'Mix Out', 'End']
COLORS = ['00FF00', 'FFFF00', 'FF0000', '3388FF', 'FFA500', 'FF0000', 'A855F7', '9CA3AF']


def normalized_grid(grid, duration):
    return sorted(set(float(t) for t in grid if 0 <= float(t) < duration))


def measure_bass(path, grid):
    """Read one bar at a time; measure 35–150 Hz RMS using a Hann-window FFT."""
    import numpy as np
    import soundfile as sf
    values = []
    with sf.SoundFile(str(path)) as stream:
        rate = stream.samplerate
        for start, end in zip(grid, grid[1:]):
            left = max(0, min(len(stream), round(start * rate)))
            right = max(left, min(len(stream), round(end * rate)))
            stream.seek(left)
            block = stream.read(right - left, dtype='float32', always_2d=True)
            n = len(block)
            if n < 32:
                values.append(0.0)
                continue
            window = np.hanning(n)
            spectrum = np.fft.rfft(block * window[:, None], axis=0)
            lo, hi = math.ceil(35 * n / rate), math.floor(150 * n / rate) + 1
            energy = 2 * np.sum(np.abs(spectrum[lo:hi]) ** 2, axis=0) / (n * np.sum(window ** 2))
            values.append(float(np.sqrt(np.mean(energy))))
    return values


def refine(raw, structure, grid, duration, bass, baseline, evidence):
    """Refine model-backed candidates; retain legacy output when evidence is weak."""
    grid = normalized_grid(grid, duration)
    if len(grid) < 8 or len(bass) != len(grid) - 1 or any(not math.isfinite(v) or v < 0 for v in bass):
        return baseline, evidence
    bar = statistics.median(b-a for a,b in zip(grid, grid[1:]))
    if bar <= 0:
        return baseline, evidence
    tol = min(.5, bar / 4)
    # Relative to this track, never a fixed absolute loudness threshold.
    reference = sorted(bass)[int(.75 * (len(bass)-1))]
    if reference <= 1e-6:
        return baseline, evidence
    def nearest(t):
        return min(range(len(grid)), key=lambda i: abs(grid[i]-t))
    def align(t):
        i = nearest(t)
        return i if abs(grid[i]-t) <= tol else None
    def sustained(i):
        return (i >= 1 and i + 4 <= len(bass)
                and bass[i] >= .83 * reference
                and statistics.median(bass[i:i+4]) >= .83 * reference)
    def full(i):
        return sustained(i) and bass[i] - bass[i-1] >= .10 * reference
    segments = [s for s in structure.get('segments', [])
                if float(s['end']) - float(s['start']) >= .1]
    boundaries = [(float(s['start']), str(s['label']).lower()) for s in segments]
    outro = min((t for t,l in boundaries if l == 'outro' and t > duration*.5), default=duration)
    raw_points = [(float(c['ms'])/1000, str(c['label']).upper()) for c in raw
                  if 0 <= float(c['ms'])/1000 < duration]
    points = {}
    for t,label in raw_points:
        i = align(t)
        if i is not None:
            points.setdefault(label, []).append((i,t))
    raw_drops = [(t,i) for t,label in raw_points if label == 'DROP'
                 for i in [align(t)] if i is not None]
    candidates = {i: f'Cue Fighter DROP at {t:.3f}s' for t,i in raw_drops}
    structural = set()
    for t,label in boundaries:
        i = align(t)
        if label != 'chorus' or i is None:
            continue
        if any(l in ('BREAK','BREAKDOWN') and abs(r-t) <= tol for r,l in raw_points):
            continue
        nearby = [(abs(r-t),r) for r,l in raw_points if l == 'DROP' and abs(r-t) <= bar+.08]
        if nearby:
            _,r = min(nearby)
            structural.add(i)
            candidates[i] = f'All-In-One chorus boundary {t:.3f}s near Cue Fighter DROP {r:.3f}s'
    slots = {c['index']+1: nearest(c['ms']/1000) for c in baseline}
    why = dict(evidence)
    original = dict(slots)
    def setslot(slot,i,message):
        slots[slot] = i
        why[slot] = message
    def clear(slot):
        slots.pop(slot,None)
        why.pop(slot,None)
    start = slots.get(1,0)
    end = slots.get(8,len(grid)-1)
    eligible = [i for i in sorted(candidates) if grid[start]+bar <= grid[i] < min(outro-.15,duration-4*bar) and i < end]
    strong = [i for i in eligible if full(i)]
    d1 = slots.get(3)
    # Establish cycle boundaries independently of bass strength so a louder
    # later chorus cannot become the first drop.
    cycle_breaks = []
    for t,label in boundaries:
        i = align(t)
        labels = ('BREAK','BREAKDOWN','CUT') if label == 'bridge' else ('BREAK','BREAKDOWN')
        if i is not None and any(l in labels and abs(r-t) <= tol for r,l in raw_points):
            cycle_breaks.append(i)
    anchor = d1 if d1 is not None else (eligible[0] if eligible else None)
    cycle_end = min(
        [i for i in cycle_breaks if anchor is not None and i > anchor]
        + ([slots[6]] if 6 in slots else [])
        + ([slots[4]] if 4 in slots else [])
        + [end]
    )
    # Keep an already strong raw first drop. A weak candidate may be
    # refined within its cycle, never beyond the next known break/drop.
    if d1 is None or not full(d1):
        alternative = next((i for i in strong if i in structural
                            and anchor is not None and anchor <= i < cycle_end), None)
        if alternative is not None:
            d1 = alternative
            setslot(3,d1,candidates[d1]+'; sustained bass entry')
    if d1 is None:
        return baseline, evidence

    # A substantial break must be supported by structure and an independent
    # cue prediction. CUT is sufficient only for a structural bridge.
    breaks = []
    for t,label in boundaries:
        i = align(t)
        if i is None or not grid[d1]+4*bar-.08 <= grid[i] < outro:
            continue
        labels = ('BREAK','BREAKDOWN','CUT') if label == 'bridge' else ('BREAK','BREAKDOWN')
        support = [(abs(r-t),r,l) for r,l in raw_points if l in labels and abs(r-t) <= tol]
        if not support:
            continue
        _,r,l = min(support)
        following = [j for j in strong if grid[j] >= grid[i]+2*bar-.08]
        if following:
            first = following[0]
            # A rising entry may lead into a nearby, corroborated phrase.
            # Prefer that phrase only when it is at least as sustained and
            # no more than two bars later. Never search arbitrary grid points.
            phrase = next((j for j in eligible if j in structural
                           and grid[first] <= grid[j] <= grid[first]+2*bar+.08
                           and sustained(j) and bass[j] >= bass[first]
                           and statistics.median(bass[j:j+4]) >= statistics.median(bass[first:first+4])), first)
            breaks.append((i,phrase,f'All-In-One {label} boundary {t:.3f}s near Cue Fighter {l} {r:.3f}s'))
    if breaks:
        br,d2,reason = min(breaks)
        setslot(4,br,reason)
        setslot(6,d2,candidates[d2]+'; sustained bass entry after corroborated break')
        clear(5)
    elif original.get(3) != d1:
        # A different first drop invalidates dependent legacy assignments.
        for slot in (2,4,5,6):
            clear(slot)

    def build_between(lo,hi,slot):
        if hi is None or lo >= hi:
            return
        explicit = [(i,t) for i,t in points.get('BUILD',[]) if lo < i < hi]
        if explicit:
            i,t = min(explicit,key=lambda p: (not any(abs(p[1]-b)<=.15 for b,_ in boundaries),p[0]))
            setslot(slot,i,f'Cue Fighter BUILD at {t:.3f}s')
            return
        # A moderate, structure-backed entry before a stronger drop may be a
        # useful buildup cue, but label it explicitly as inferred in evidence.
        inferred = []
        for i,t in points.get('DROP',[]):
            if not lo < i < hi or not 2*bar-.08 <= grid[hi]-grid[i]:
                continue
            if i >= len(bass) or bass[i] >= .83*reference or not sustained(hi):
                continue
            section = [(abs(b-t),b,l) for b,l in boundaries if l in ('verse','chorus') and abs(b-t)<=tol]
            if section:
                _,b,l = min(section)
                inferred.append((i,t,b,l))
        if inferred:
            i,t,b,l = max(inferred)
            setslot(slot,i,f'Inferred buildup/entry: Cue Fighter DROP {t:.3f}s at All-In-One {l} {b:.3f}s; lower bass than following drop')
    if slots.get(2) is not None and not start < slots[2] < d1:
        clear(2)
    if 2 not in slots:
        build_between(start,d1,2)
    if 4 in slots and 6 in slots and 5 not in slots:
        build_between(slots[4],slots[6],5)
    # Never create overlapping or out-of-order pad positions. Keep Mix Out
    # and End unchanged unless a changed drop would conflict with them.
    for slot in (2,3,4,5,6,7):
        if slot not in slots:
            continue
        before = [i for s,i in slots.items() if s < slot]
        after = [i for s,i in slots.items() if s > slot]
        if (before and slots[slot] <= max(before)) or (after and slots[slot] >= min(after)):
            return baseline, evidence
    why['_refinement'] = {
        'method': 'structure-backed candidates with relative bass evidence',
        'bass_reference': reference,
        'strong_drop_candidates_s': [grid[i] for i in strong],
        'candidate_positions_s': [grid[i] for i in eligible],
        'experimental': True,
    }
    result = [dict(index=s-1,ms=round(grid[i]*1000),label=NAMES[s-1],color=COLORS[s-1])
              for s,i in sorted(slots.items())]
    return result, why

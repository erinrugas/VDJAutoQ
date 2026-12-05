"""Alternative cue profiles for comparing pretrained predictions."""
import math

PROFILES = ('autoq', 'native', 'structure', 'hybrid')
COLORS = {'INTRO':'00FF00','START':'00FF00','BUILD':'FFFF00','DROP':'FF0000',
          'BREAK':'3388FF','BRIDGE':'3388FF','CUT':'9CA3AF','OUTRO':'A855F7',
          'END':'9CA3AF','VERSE':'FFFF00','CHORUS':'FF0000','INST':'14B8A6',
          'SOLO':'FFA500'}


def profile_cues(profile, raw, structure, duration, limit=8, selection='chronological'):
    """Return chronological cues and an uncapped candidate report.

    Native retains detector labels, timestamps and colors. Structure uses
    section starts, not invented DJ labels. Hybrid combines the two sources
    and prefers the native entry when they agree within 150 ms.
    """
    if profile not in PROFILES[1:]:
        raise ValueError('Unknown alternative profile')
    if not 1 <= limit <= 16:
        raise ValueError('Cue limit must be 1–16')
    candidates = []
    def add(ms, label, color, source):
        ms = float(ms)
        if not math.isfinite(ms) or not 0 <= ms < duration*1000:
            return
        label = str(label)
        color = str(color or COLORS.get(label.upper(), '9CA3AF'))
        candidates.append(dict(ms=round(ms), label=label, color=color, source=source))
    if profile in ('native','hybrid'):
        for c in raw:
            add(c['ms'], c['label'], c.get('color'), 'Cue Fighter')
    if profile in ('structure','hybrid'):
        for s in structure.get('segments', []):
            if s['end'] <= s['start']:
                continue
            ms = float(s['start'])*1000
            if profile == 'hybrid' and any(c['source']=='Cue Fighter' and abs(c['ms']-ms)<=150 for c in candidates):
                continue
            add(ms, s['label'], None, 'All-In-One')
    candidates.sort(key=lambda c:c['ms'])
    # Preserve the uncapped list for inspection; never hide truncation.
    if selection not in ('chronological','balanced','musical'):
        raise ValueError('Unknown candidate selection')
    if selection == 'chronological':
        selected = candidates[:limit]
    else:
        # Rank actual candidates, never synthesize evenly spaced timestamps.
        # Structural agreement is evidence, not a calibrated probability.
        boundaries = [1000*float(s['start']) for s in structure.get('segments',[])]
        def importance(c):
            label = c['label'].upper()
            weight = {'INTRO':2,'OUTRO':3,'DROP':3,'BUILD':2,'BREAK':2,
                      'CHORUS':2,'BRIDGE':2,'CUT':0}.get(label,1)
            agreement = any(abs(c['ms']-t)<=250 for t in boundaries)
            return weight + int(agreement)
        selected = []
        pool = list(candidates)
        if pool:
            selected.append(pool.pop(0))
        if pool and limit > 1:
            selected.append(pool.pop(-1))
        while pool and len(selected)<limit:
            def score(c):
                distance = min(abs(c['ms']-p['ms']) for p in selected)
                coverage = distance/max(1,duration*1000)
                return coverage + (0.035*importance(c) if selection=='musical' else 0)
            # Only remove near-coincident entries; repeated distant labels
            # may represent legitimate separate sections.
            pool = [c for c in pool if all(abs(c['ms']-p['ms'])>750 for p in selected)]
            if not pool:
                break
            chosen = max(pool,key=score)
            selected.append(chosen)
            pool.remove(chosen)
        selected.sort(key=lambda c:c['ms'])
    if not selected:
        raise ValueError('No valid cue candidates for profile')
    cues = [dict(index=i, ms=c['ms'], label=c['label'], color=c['color'])
            for i,c in enumerate(selected)]
    evidence = dict(profile=profile, candidate_count=len(candidates),
                    exported_count=len(cues), truncated=len(candidates)-len(cues),
                    candidates=candidates, selection=selection)
    return cues, evidence

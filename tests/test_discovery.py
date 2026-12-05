import unittest
from vdjautoq.discovery import discover

def cue(slot,i): return dict(index=slot-1,ms=i*2000)
def feat(k,e): return [e,.5]+[float(i==k) for i in range(8)]+[float(i==k) for i in range(12)]
def beat(k,e): return [e,e]+[float(i==k) for i in range(16)]*2
def fixtures():
    sections=[(8,0,.4),(16,1,1.),(8,2,.4),(16,1,1.),(8,3,.4)]
    f=[]; r=[]; b=[]
    for count,k,e in sections:
        f.extend([feat(k,e)]*count)
        r.extend([beat(k,e)]*count)
        b.extend([[e,e,e]]*count)
    return list(range(0,114,2)),f,r,b

class DiscoveryTests(unittest.TestCase):
    def test_late_drop_reconsidered_with_earlier_distinct_cycle(self):
        grid,f,r,b=fixtures()
        base=[cue(1,0),cue(3,32),cue(8,56)]
        result,why=discover([],{},grid,f,r,b,base,{})
        slots={c['index']+1:c['ms'] for c in result}
        self.assertEqual(slots[3],16000)
        self.assertEqual(slots[4],48000)
        self.assertEqual(slots[6],64000)
        self.assertEqual(len(why['_discovery']['candidates']),51)

    def test_flat_track_does_not_invent_sections(self):
        grid=list(range(0,82,2))
        base=[cue(1,0),cue(8,40)]
        result,_=discover([],{},grid,[feat(0,1.)]*40,[beat(0,1.)]*40,[[1.]*3]*40,base,{})
        self.assertEqual(result,base)

    def test_missing_features_fallback_is_explained(self):
        base=[cue(1,0),cue(8,40)]
        result,why=discover([],{},list(range(0,82,2)),[],[],[],base,{})
        self.assertEqual(result,base)
        self.assertIn('invalid audio',why['_discovery']['decision'])

    def test_short_existing_break_is_reconsidered_as_cycle(self):
        grid,f,r,b=fixtures()
        base=[cue(1,0),cue(3,8),cue(4,16),cue(6,18),cue(8,56)]
        result,why=discover([],{},grid,f,r,b,base,{})
        slots={c['index']+1:c['ms'] for c in result}
        self.assertEqual(slots[3],16000)
        self.assertEqual(slots[4],48000)
        self.assertEqual(slots[6],64000)

    def test_supported_existing_cycle_is_retained(self):
        grid,f,r,b=fixtures()
        base=[cue(1,0),cue(3,8),cue(4,24),cue(6,32),cue(8,56)]
        result,_=discover([],{},grid,f,r,b,base,{})
        slots={c['index']+1:c['ms'] for c in result}
        self.assertEqual([slots[k] for k in (3,4,6)],[16000,48000,64000])

    def test_single_loud_bar_is_not_sustained_arrival(self):
        grid=list(range(0,82,2))
        levels=[.2]*40
        levels[8]=1.
        baseline=[cue(1,0),cue(8,40)]
        result,why=discover([],{},grid,[feat(0,e) for e in levels],[beat(0,.2)]*40,[[e]*3 for e in levels],baseline,{})
        self.assertEqual(result,baseline)
        self.assertFalse(next(r for r in why['_discovery']['candidates'] if r['bar']==8)['sustained_impact'])

    def test_late_gradual_recovery_is_not_exit(self):
        levels=[1.]*72+[.2]*4+[.2+.08*i for i in range(1,11)]+[1.]*14
        grid=list(range(0,202,2))
        baseline=[cue(1,0),cue(3,8),cue(8,100)]
        result,_=discover([],{},grid,[feat(0,e) for e in levels],[beat(0,e) for e in levels],[[e]*3 for e in levels],baseline,{})
        self.assertNotIn(7,[c['index']+1 for c in result])

    def test_corroborated_subtle_arrangement_arrival(self):
        grid=list(range(0,82,2))
        f=[feat(0,1.)]*40
        r=[beat(0,1.)]*40
        for i in range(12,40):
            f[i]=[1.,.5]+[.92,.08]+[0.]*6+[.8,.2]+[0.]*10
            r[i]=[1.,1.]+[.93,.07]+[0.]*14+[.93,.07]+[0.]*14
        base=[cue(1,0),cue(8,40)]
        result,why=discover([dict(ms=24000,label='DROP')],dict(segments=[dict(start=24,label='chorus')]),grid,f,r,[[1.]*3]*40,base,{})
        self.assertEqual(next(c['ms'] for c in result if c['index']==2),24000)
        self.assertTrue(next(c for c in why['_discovery']['candidates'] if c['bar']==12)['relative_arrival'])

    def test_rejection_diagnostics_on_flat_track(self):
        grid=list(range(0,82,2))
        baseline=[cue(1,0),cue(8,40)]
        _,why=discover([],{},grid,[feat(0,1.)]*40,[beat(0,1.)]*40,[[1.]*3]*40,baseline,{})
        self.assertTrue(all(c['rejections'] for c in why['_discovery']['candidates']))

    def test_continuous_groove_phrase_cycle_without_quiet_break(self):
        grid=list(range(0,114,2))
        kinds=[0]*8+[1]*16+[2]*16+[1]*16
        f=[feat(k,1.) for k in kinds]
        rhythm=[beat(k,1.) for k in kinds]
        structure=dict(segments=[dict(start=i*2,label=l) for i,l in ((0,'intro'),(8,'chorus'),(24,'verse'),(40,'chorus'),(48,'verse'))])
        base=[cue(1,0),cue(3,40),cue(8,56)]
        result,why=discover([],structure,grid,f,rhythm,[[1.]*3]*56,base,{})
        slots={c['index']+1:c['ms'] for c in result}
        self.assertEqual(slots[3],16000)
        self.assertEqual(slots[6],80000)
        self.assertNotIn(4,slots)

    def test_flat_repeated_chorus_labels_do_not_create_cycle(self):
        grid=list(range(0,114,2))
        base=[cue(1,0),cue(3,40),cue(8,56)]
        structure=dict(segments=[dict(start=i*2,label='chorus') for i in (8,24,40)])
        result,_=discover([],structure,grid,[feat(0,1.)]*56,[beat(0,1.)]*56,[[1.]*3]*56,base,{})
        self.assertEqual(result,base)

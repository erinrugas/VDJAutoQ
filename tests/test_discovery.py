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

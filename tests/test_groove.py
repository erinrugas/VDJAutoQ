import unittest
from vdjautoq.groove import select_groove

def feat(kind,energy=1.):
    return [energy,.5]+[float(i==kind) for i in range(8)]+[float(i==kind) for i in range(12)]
def beat(kind,strength=1.):
    return [strength,strength]+[float(i==kind) for i in range(16)]*2
def cue(slot,i): return dict(index=slot-1,ms=i*2000)
def raw(*events): return [dict(ms=i*2000,label=l) for i,l in events]
def sections(*events): return dict(segments=[dict(start=i*2,label=l) for i,l in events])

class GrooveTests(unittest.TestCase):
    def test_later_groove_return_without_native_drop_label(self):
        grid=list(range(0,122,2))
        features=[feat(0)]*8+[feat(1)]*20+[feat(2,.85)]*8+[feat(3)]*24
        rhythm=[beat(0)]*8+[beat(3)]*20+[beat(7,.55)]*8+[beat(5)]*24
        baseline=[cue(1,0),cue(3,8),cue(8,60)]
        final,why=select_groove(raw((8,'DROP'),(28,'BREAK')),sections((28,'bridge'),(36,'chorus')),grid,features,rhythm,baseline,{})
        self.assertEqual({c['index']+1:c['ms'] for c in final},{1:0,3:16000,4:56000,6:72000,8:120000})
        self.assertTrue(why['_groove']['experimental'])

    def test_native_arrival_without_chorus_label(self):
        grid=list(range(0,82,2))
        features=[feat(0)]*12+[feat(1)]*28
        rhythm=[beat(0)]*12+[beat(5)]*28
        final,_=select_groove(raw((12,'DROP')),sections((12,'verse')),grid,features,rhythm,[cue(1,0),cue(8,40)],{})
        self.assertEqual({c['index']+1:c['ms'] for c in final},{1:0,3:24000,8:80000})

    def test_no_second_arrival_without_break_or_build(self):
        grid=list(range(0,82,2))
        features=[feat(0)]*8+[feat(1)]*12+[feat(2)]*20
        rhythm=[beat(0)]*8+[beat(3)]*12+[beat(7)]*20
        baseline=[cue(1,0),cue(3,8),cue(8,40)]
        final,_=select_groove(raw((20,'DROP')),sections((20,'chorus')),grid,features,rhythm,baseline,{})
        self.assertEqual(final,baseline)

    def test_cut_alone_does_not_become_drop(self):
        grid=list(range(0,82,2))
        features=[feat(0)]*12+[feat(1)]*28
        rhythm=[beat(0)]*12+[beat(5)]*28
        baseline=[cue(1,0),cue(8,40)]
        self.assertEqual(select_groove(raw((12,'CUT')),{},grid,features,rhythm,baseline,{})[0],baseline)

    def test_invalid_features_keep_baseline(self):
        baseline=[cue(1,0),cue(8,40)]
        self.assertEqual(select_groove([],{},list(range(0,82,2)),[],[],baseline,{}),(baseline,{}))

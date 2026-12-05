import unittest
from vdjautoq.arrangement import adapt

def row(energy,activity,kind):
    return [energy,activity]+[float(i==kind) for i in range(8)]+[float(i==kind) for i in range(12)]
def cue(slot,t): return dict(index=slot-1,ms=t*1000)
def raw(*events): return [dict(ms=t*1000,label=l) for t,l in events]
def structure(*events): return dict(segments=[dict(start=t,label=l) for t,l in events])

class ArrangementTests(unittest.TestCase):
    def test_continuous_groove_recovers_two_arrivals(self):
        grid=list(range(0,82,2))
        features=[row(.85,.7,0)]*8+[row(1.,1.,1)]*12+[row(.82,.55,2)]*8+[row(1.,1.,1)]*12
        baseline=[cue(1,0),cue(8,80)]
        result,why=adapt(raw((16,'DROP'),(40,'BREAK'),(56,'DROP')),structure((16,'chorus'),(40,'bridge'),(56,'chorus')),grid,features,baseline,{})
        self.assertEqual({c['index']+1:c['ms'] for c in result},{1:0,3:16000,4:40000,6:56000,8:80000})
        self.assertEqual(why['_arrangement']['interpretation'],'continuous-energy')

    def test_repeated_chorus_without_break_does_not_invent_second_drop(self):
        grid=list(range(0,82,2))
        features=[row(.85,.7,0)]*8+[row(1.,1.,1)]*12+[row(.95,.95,2)]*8+[row(1.,1.,1)]*12
        baseline=[cue(1,0),cue(3,16),cue(8,80)]
        result,_=adapt(raw((16,'DROP'),(56,'DROP')),structure((16,'chorus'),(40,'verse'),(56,'chorus')),grid,features,baseline,{})
        self.assertEqual(result,baseline)

    def test_high_contrast_preserves_existing_result(self):
        grid=list(range(0,82,2))
        features=[row(.1,.2,0)]*8+[row(1.,1.,1)]*32
        baseline=[cue(1,0),cue(3,16),cue(8,80)]
        result,why=adapt(raw((16,'DROP')),structure((16,'chorus')),grid,features,baseline,{})
        self.assertEqual(result,baseline)
        self.assertEqual(why['_arrangement']['interpretation'],'high-contrast')

    def test_explicit_build_can_be_reclassified_before_local_arrival(self):
        grid=list(range(0,82,2))
        features=[row(.85,.7,0)]*8+[row(.9,.8,0)]*4+[row(1.,1.,1)]*28
        baseline=[cue(1,0),cue(3,16),cue(8,80)]
        result,_=adapt(raw((16,'BUILD'),(24,'DROP')),structure((16,'verse'),(24,'chorus')),grid,features,baseline,{})
        self.assertEqual({c['index']+1:c['ms'] for c in result},{1:0,2:16000,3:24000,8:80000})

    def test_missing_features_leave_baseline(self):
        baseline=[cue(1,0),cue(8,80)]
        self.assertEqual(adapt([],{},list(range(0,82,2)),[],baseline,{}),(baseline,{}))

    def test_local_correction_cannot_cross_unassigned_bridge(self):
        grid=list(range(0,82,2))
        features=[row(.85,.7,0)]*8+[row(.9,.8,0)]*2+[row(.82,.55,2)]*2+[row(1.,1.,1)]*28
        baseline=[cue(1,0),cue(3,16),cue(8,80)]
        result,_=adapt(raw((16,'BUILD'),(16,'DROP'),(20,'BREAK'),(24,'DROP')),structure((16,'verse'),(20,'bridge'),(24,'chorus')),grid,features,baseline,{})
        self.assertEqual(next(c['ms'] for c in result if c['index']==2),16000)

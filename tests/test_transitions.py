import unittest
from vdjautoq.transitions import improve
from vdjautoq.musical import meter_from_beats

def cue(slot,t):
    return dict(index=slot-1,ms=t*1000)
def model(*events):
    return [dict(ms=t*1000,label=l) for t,l in events]
def sections(*events):
    return dict(segments=[dict(start=t,label=l) for t,l in events])

class TransitionTests(unittest.TestCase):
    def test_next_bar_drop_with_independent_chorus_support(self):
        grid=list(range(0,82,2))
        bands=[[.1,.1,.1]]*8+[[.2,.2,.2]]+[[1.,1.,1.]]*6+[[.1,.1,.1]]*5+[[1.,1.,1.]]*20
        baseline=[cue(1,0),cue(3,16),cue(6,40),cue(8,80)]
        result,why=improve(model((16,'DROP'),(18,'DROP'),(30,'BREAK'),(40,'DROP')),sections((18,'chorus'),(30,'bridge'),(40,'chorus')),grid,bands,baseline,{})
        slots={c['index']+1:c['ms'] for c in result}
        # Four-bar sustained median includes the following drop, so a weak
        # first bar can be retained; the distinct breakdown must be recovered.
        self.assertEqual(slots[4],30000)
        self.assertEqual(slots[6],40000)
        self.assertIn(slots[3],(16000,18000))
        self.assertTrue(why['_multiband']['experimental'])

    def test_louder_later_cycle_cannot_replace_first(self):
        grid=list(range(0,82,2))
        bands=[[.1,.1,.1]]*8+[[.5,.5,.5]]*12+[[.1,.1,.1]]*8+[[1.,1.,1.]]*12
        baseline=[cue(1,0),cue(3,16),cue(4,40),cue(6,56),cue(8,80)]
        result,_=improve(model((16,'DROP'),(40,'BREAK'),(56,'DROP')),sections((16,'chorus'),(40,'bridge'),(56,'chorus')),grid,bands,baseline,{})
        self.assertEqual(result,baseline)

    def test_missing_evidence_does_not_create_cues(self):
        grid=list(range(0,82,2))
        baseline=[cue(1,0),cue(3,16),cue(8,80)]
        for bands in ([],[[0.,0.,0.]]*40,[[1.,float('nan'),1.]]*40):
            self.assertEqual(improve([],{},grid,bands,baseline,{}),(baseline,{}))

    def test_sparse_beats_do_not_claim_stable_meter(self):
        grid=list(range(0,20,2))
        self.assertIsNone(meter_from_beats([i*.5 for i in range(16)],grid))

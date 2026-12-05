import unittest
from vdjautoq.cli import select
from vdjautoq.refine import refine
from vdjautoq.musical import classify


def raw(*events):
    return [{'ms': round(t*1000), 'label': label} for t,label in events]


def structure(*events, duration=80):
    return {'segments': [{'start': t, 'end': end, 'label': label}
                        for (t,label),end in zip(events,[t for t,_ in events[1:]]+[duration])]}


class RefineTests(unittest.TestCase):
    def test_two_cycles_with_rising_entries(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(8,'DROP'),(18,'DROP'),(36,'CUT'),
                    (44,'DROP'),(52,'DROP'),(54,'DROP'))
        sections = structure((0,'intro'),(8,'verse'),(20,'chorus'),(36,'bridge'),
                             (44,'chorus'),(56,'chorus'),(68,'outro'))
        bass = [.08]*4 + [.35]*5 + [.04] + [.95]*8 + [.12]*4 + [.35]*4 + [.85,.89] + [.98]*6 + [.1]*5
        self.assertEqual(len(bass),len(grid)-1)
        before,evidence = select(model,sections,grid,80)
        after,why = refine(model,sections,grid,80,bass,before,evidence)
        slots = {c['index']+1:c['ms'] for c in after}
        self.assertEqual(slots,{1:0,2:8000,3:20000,4:36000,5:44000,6:56000,7:68000,8:78000})
        self.assertIn('Inferred',why[2])
        self.assertIn('Inferred',why[5])
        self.assertEqual([c['ms'] for c in after], sorted(set(c['ms'] for c in after)))

    def test_keep_strong_first_drop_and_do_not_invent_second(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(16,'DROP'),(32,'DROP'),(48,'DROP'))
        sections = structure((0,'intro'),(16,'chorus'),(32,'chorus'),(48,'chorus'),(64,'outro'))
        bass = [.1]*8 + [.9]*24 + [.1]*7
        before,evidence = select(model,sections,grid,80)
        after,why = refine(model,sections,grid,80,bass,before,evidence)
        self.assertEqual(after,before)
        self.assertNotIn(6,why)

    def test_louder_second_drop_does_not_replace_first(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(16,'DROP'),(40,'BREAK'),(56,'DROP'))
        sections = structure((0,'intro'),(16,'chorus'),(40,'bridge'),
                             (56,'chorus'),(72,'outro'))
        bass = [.1]*8 + [.7]*12 + [.1]*8 + [1.0]*11
        before,evidence = select(model,sections,grid,80)
        after,why = refine(model,sections,grid,80,bass,before,evidence)
        slots = {c['index']+1:c['ms'] for c in after}
        self.assertEqual(slots[3],16000)
        self.assertEqual(slots[4],40000)
        self.assertEqual(slots[6],56000)
        self.assertNotIn(2,slots)
        final, report = classify(model,sections,grid,80,bass,after,why)
        self.assertEqual(final,after)
        self.assertIn('Retained baseline',report['_musical']['decision'])
        self.assertEqual({c['index']+1:c['ms'] for c in final}[6],56000)

    def test_qualified_first_drop_preserves_established_dependents(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(8,'BUILD'),(16,'DROP'),(40,'BREAK'),(48,'BUILD'),(56,'DROP'))
        sections = structure((0,'intro'),(16,'chorus'),(40,'bridge'),(56,'chorus'),(72,'outro'))
        bass = [.1]*8 + [.8]*12 + [.7]*8 + [1.0]*11
        before,evidence = select(model,sections,grid,80)
        after,why = refine(model,sections,grid,80,bass,before,evidence)
        final,report = classify(model,sections,grid,80,bass,after,why)
        self.assertEqual(final,after)
        slots={c['index']+1:c['ms'] for c in final}
        self.assertEqual([slots[k] for k in (2,3,4,5,6)],[8000,16000,40000,48000,56000])
        self.assertTrue(next(r for r in report['_musical']['candidates'] if r['seconds']==16)['drop'])
        self.assertFalse(next(r for r in report['_musical']['candidates'] if r['seconds']==40)['breakdown'])

    def test_missing_or_silent_measurements_keep_baseline(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(16,'DROP'))
        sections = structure((0,'intro'),(16,'chorus'),(64,'outro'))
        before,evidence = select(model,sections,grid,80)
        for bass in ([],[0.0]*39,[float('nan')]*39):
            self.assertEqual(refine(model,sections,grid,80,bass,before,evidence),(before,evidence))

    def test_chorus_with_break_evidence_is_not_promoted_to_drop(self):
        grid = list(range(0,80,2))
        model = raw((0,'INTRO'),(16,'DROP'),(32,'BREAK'),(34,'DROP'),(48,'DROP'))
        sections = structure((0,'intro'),(16,'chorus'),(32,'chorus'),(64,'outro'))
        bass = [.1]*8 + [.9]*8 + [.1]*8 + [.9]*8 + [.1]*7
        before,evidence = select(model,sections,grid,80)
        after,why = refine(model,sections,grid,80,bass,before,evidence)
        slots = {c['index']+1:c['ms'] for c in after}
        self.assertEqual(slots[4],32000)
        self.assertEqual(slots[6],48000)
        self.assertNotEqual(slots[6],32000)


if __name__ == '__main__':
    unittest.main()

import unittest
from vdjautoq.cli import select

class SelectorTests(unittest.TestCase):
    def test_fixed_slots_and_no_fabricated_build(self):
        cues, evidence = select([{'ms':8000,'label':'DROP'}], {'segments':[{'start':0,'end':8,'label':'intro'},{'start':8,'end':24,'label':'chorus'},{'start':24,'end':40,'label':'outro'}]}, list(range(0,40,2)),40)
        self.assertEqual([c['index'] for c in cues],[0,2,6,7])
        self.assertEqual(cues[1]['ms'],8000)
    def test_reject_short_grid(self):
        with self.assertRaises(ValueError): select([],{'segments':[]},[0,2],4)

if __name__=='__main__': unittest.main()

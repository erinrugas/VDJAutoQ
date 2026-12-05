import unittest
from unittest.mock import patch
from vdjautoq.profiles import profile_cues
from vdjautoq.wizard import choose, number

class FoundationTests(unittest.TestCase):
    def test_balanced_spans_track(self):
        raw=[dict(ms=i*2000,label='CUT') for i in range(1,50)]
        for method in ('balanced','musical'):
            cues,report=profile_cues('native',raw,{},100,8,method)
            self.assertEqual(len(cues),8)
            self.assertEqual(cues[0]['ms'],2000)
            self.assertEqual(cues[-1]['ms'],98000)
            self.assertEqual(len(report['candidates']),49)
            self.assertTrue(all(c['ms'] in [r['ms'] for r in raw] for c in cues))
    def test_nearby_candidates_filtered(self):
        raw=[dict(ms=i,label='DROP') for i in (0,100,200,9000,18000)]
        cues,_=profile_cues('native',raw,{},20,8,'balanced')
        self.assertEqual([c['ms'] for c in cues],[0,9000,18000])
    def test_menu_invalid_then_valid(self):
        with patch('builtins.input',side_effect=['bad','2']):
            self.assertEqual(choose('Test',['A','B']),1)
    def test_number_validation(self):
        with patch('builtins.input',side_effect=['17','0','8']):
            self.assertEqual(number('Threads',4,1,16),8)

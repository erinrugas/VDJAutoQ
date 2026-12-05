import unittest
from vdjautoq.profiles import profile_cues

class ProfileTests(unittest.TestCase):
    def setUp(self):
        self.raw = [dict(ms=12000,label='DROP',color='CC0000'),
                    dict(ms=100,label='INTRO',color='00CC00'),
                    dict(ms=8000,label='BUILD',color='CCCC00')]
        self.structure = {'segments':[
            dict(start=.12,end=12.08,label='intro'),
            dict(start=12.08,end=20,label='chorus'),
            dict(start=20,end=30,label='outro')]}
    def test_native_keeps_raw_values(self):
        cues,evidence=profile_cues('native',self.raw,self.structure,30)
        self.assertEqual([c['label'] for c in cues],['INTRO','BUILD','DROP'])
        self.assertEqual([c['ms'] for c in cues],[100,8000,12000])
        self.assertEqual(cues[-1]['color'],'CC0000')
    def test_structure_keeps_labels(self):
        cues,_=profile_cues('structure',self.raw,self.structure,30)
        self.assertEqual([c['label'] for c in cues],['intro','chorus','outro'])
    def test_hybrid_prefers_native_near_boundary(self):
        cues,_=profile_cues('hybrid',self.raw,self.structure,30)
        self.assertEqual([c['ms'] for c in cues],[100,8000,12000,20000])
    def test_limit_retains_full_report(self):
        cues,evidence=profile_cues('native',self.raw,self.structure,30,2)
        self.assertEqual(len(cues),2)
        self.assertEqual(evidence['truncated'],1)
        self.assertEqual(len(evidence['candidates']),3)
    def test_invalid_limit_and_empty_candidates(self):
        for args in [('native',[],{},30,8),('native',self.raw,{},30,17)]:
            with self.assertRaises(ValueError):
                profile_cues(*args)
    def test_out_of_range(self):
        cues,_=profile_cues('native',self.raw+[dict(ms=-1,label='CUT'),dict(ms=30000,label='CUT')],{},30)
        self.assertEqual(len(cues),3)

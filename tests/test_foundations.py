import unittest
import tempfile
from pathlib import Path
from vdjautoq.cli import profile_report_paths, write_failure_report, load
from unittest.mock import patch
from vdjautoq.profiles import profile_cues
from vdjautoq.wizard import choose, number, path_prompt, menu_fits, NAVIGATION_FOOTER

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
        with patch('vdjautoq.wizard.fancy',return_value=False), patch('builtins.input',side_effect=['bad','2']):
            self.assertEqual(choose('Test',['A','B']),1)
    def test_number_validation(self):
        with patch('builtins.input',side_effect=['17','0','8']):
            self.assertEqual(number('Threads',4,1,16),8)

    def test_profile_evidence_isolated_by_selection(self):
        with tempfile.TemporaryDirectory() as td:
            work=Path(td)
            a=profile_report_paths(work,'native','chronological',8)
            b=profile_report_paths(work,'native','balanced',8)
            self.assertEqual(a[1].name,'native-chronological-8.evidence.json')
            self.assertEqual(b[1].name,'native-balanced-8.evidence.json')
            self.assertEqual(len(set(a+b)),4)

    def test_failure_report_creates_missing_cache(self):
        with tempfile.TemporaryDirectory() as td:
            cache=Path(td)/'missing'/'cache'
            failures=[dict(file='unreadable.mp3',error='permission denied')]
            self.assertTrue(write_failure_report(cache,failures))
            self.assertEqual(load(cache/'last-failures.json'),failures)

    def test_failure_report_io_error_does_not_raise(self):
        with tempfile.TemporaryDirectory() as td:
            cache=Path(td)/'not-a-directory'
            cache.write_text('blocked')
            self.assertFalse(write_failure_report(cache,[dict(file='bad.mp3')]))

    def test_path_prompt_expands_home(self):
        with patch('builtins.input',return_value='~/Music/My Playlist'):
            self.assertEqual(path_prompt('Folder','~/Music'),str(Path.home()/'Music/My Playlist'))

    def test_blank_path_is_not_current_directory(self):
        with patch('builtins.input',return_value=''):
            self.assertIsNone(path_prompt('Folder','~/Music'))

    def test_path_variables_and_optional_quotes(self):
        with patch.dict('os.environ',{'AUTOQ_TEST_MUSIC':'/tmp/My Music'}):
            for value in ('$AUTOQ_TEST_MUSIC/Playlist', '${AUTOQ_TEST_MUSIC}/Playlist', '"$AUTOQ_TEST_MUSIC/Playlist"', "'$AUTOQ_TEST_MUSIC/Playlist'"):
                with patch('builtins.input',return_value=value):
                    self.assertEqual(path_prompt('Folder','~/Music'),'/tmp/My Music/Playlist')

    def test_unknown_variable_reprompts(self):
        with patch.dict('os.environ',{'HOME':'/tmp/home'},clear=True), patch('builtins.input',side_effect=['$AUTOQ_MISSING/Playlist','$HOME/Music']):
            self.assertEqual(path_prompt('Folder','~/Music'),'/tmp/home/Music')

    def test_path_is_not_shell_execution(self):
        with patch('builtins.input',return_value='/tmp/Music; echo hello'):
            self.assertEqual(path_prompt('Folder','~/Music'),'/tmp/Music; echo hello')

    def test_menu_width_accounts_for_footer_and_wrap(self):
        options=['Prepare music','Preview cues only','Exit']
        self.assertFalse(menu_fits('Action',options,40,24))
        self.assertFalse(menu_fits('Action',options,len(NAVIGATION_FOOTER),24))
        self.assertTrue(menu_fits('Action',options,len(NAVIGATION_FOOTER)+1,24))

    def test_menu_height_accounts_for_cursor_movement(self):
        self.assertFalse(menu_fits('Action',['Prepare music','Exit'],80,5))
        self.assertTrue(menu_fits('Action',['Prepare music','Exit'],80,6))

    def test_narrow_terminal_uses_numbered_fallback(self):
        with patch('vdjautoq.wizard.fancy',return_value=True), patch('vdjautoq.wizard.shutil.get_terminal_size',return_value=(40,24)), patch('builtins.input',return_value='2'):
            self.assertEqual(choose('Action',['Prepare music','Exit']),1)

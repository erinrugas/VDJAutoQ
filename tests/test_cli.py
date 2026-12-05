import unittest
import tempfile, sys, subprocess, io
from pathlib import Path
from contextlib import redirect_stderr
from unittest.mock import patch
from vdjautoq.cli import main, run_engine
from vdjautoq.cli import select

class SelectorTests(unittest.TestCase):
    def test_fixed_slots_and_no_fabricated_build(self):
        cues, evidence = select([{'ms':8000,'label':'DROP'}], {'segments':[{'start':0,'end':8,'label':'intro'},{'start':8,'end':24,'label':'chorus'},{'start':24,'end':40,'label':'outro'}]}, list(range(0,40,2)),40)
        self.assertEqual([c['index'] for c in cues],[0,2,6,7])
        self.assertEqual(cues[1]['ms'],8000)
    def test_reject_short_grid(self):
        with self.assertRaises(ValueError): select([],{'segments':[]},[0,2],4)

class OutputTests(unittest.TestCase):
    def test_engine_capture(self):
        with tempfile.TemporaryDirectory() as td:
            log = Path(td) / 'engine.log'
            run_engine([sys.executable, '-c', 'print("engine diagnostic")'], cwd=td, log=log)
            self.assertIn('engine diagnostic', log.read_text())
    def test_verbose_passthrough(self):
        with tempfile.TemporaryDirectory() as td, patch('vdjautoq.cli.subprocess.run') as run:
            run_engine(['engine'], cwd=td, log=Path(td)/'engine.log', verbose=True)
            run.assert_called_once_with(['engine'], cwd=td, check=True)
    def test_conflicting_output_modes(self):
        with patch.object(sys, 'argv', ['autoq', '--verbose', '--quiet']), redirect_stderr(io.StringIO()):
            with self.assertRaises(SystemExit) as exc:
                main()
            self.assertEqual(exc.exception.code, 2)

if __name__=='__main__': unittest.main()

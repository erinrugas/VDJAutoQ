import os
import subprocess
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from vdjautoq.wizard import configure

class IntegrationTests(unittest.TestCase):
    def test_preview_back_keeps_previous_answers(self):
        with tempfile.TemporaryDirectory() as td:
            # Action, source action, profile, speed, device, mode, review.
            with patch('vdjautoq.wizard.choose',side_effect=[1,0,0,0,0,0,2,1,1]), \
                 patch('vdjautoq.wizard.path_prompt',return_value=td), \
                 patch('vdjautoq.wizard.modern_ui.enabled',return_value=False), \
                 patch('builtins.input',side_effect=['8','3','4']):
                args=configure()
            self.assertIn('--preview',args)
            self.assertEqual(args[args.index('--threads')+1],'8')
            self.assertEqual(args[args.index('--batch-size')+1],'4')
            self.assertIn('--verbose',args)
            self.assertNotIn('--in-place',args)

    def test_installer_distro_detection_without_installation(self):
        root=Path(__file__).resolve().parents[1]
        for content,manager in [('ID=cachyos\nID_LIKE=arch\n','pacman'),
                                ('ID=linuxmint\nID_LIKE="ubuntu debian"\n','apt'),
                                ('ID=nobara\nID_LIKE=fedora\n','dnf'),
                                ('ID=opensuse-tumbleweed\nID_LIKE="suse opensuse"\n','zypper'),
                                ('ID=nixos\n','unknown')]:
            with self.subTest(manager=manager), tempfile.TemporaryDirectory() as td:
                fixture=Path(td)/'os-release'; fixture.write_text(content)
                env=dict(os.environ,AUTOQ_OS_RELEASE=str(fixture))
                run=subprocess.run(['bash',str(root/'install.sh'),'--check-only'],env=env,text=True,capture_output=True)
                self.assertIn('Detected package manager: '+manager,run.stdout)
                self.assertIn(run.returncode,(0,1))
                self.assertFalse((Path(td)/'beat').exists())

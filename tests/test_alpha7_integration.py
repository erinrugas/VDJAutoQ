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
            # Preview, folder, CPU back, folder again, CPU entry, limit,
            # advanced, profile, speed, device, batch, mode, review back, mode, run.
            with patch('vdjautoq.wizard.choose',side_effect=[1,0,1,0,0,1,1,0,0,0,2,0,1,1,0]), \
                 patch('vdjautoq.wizard.path_prompt',return_value=td), \
                 patch('vdjautoq.wizard.modern_ui.enabled',return_value=False), \
                 patch('builtins.input',side_effect=['8']):
                args=configure()
            self.assertIn('--preview',args)
            self.assertEqual(args[args.index('--threads')+1],'8')
            self.assertEqual(args[args.index('--batch-size')+1],'4')
            self.assertEqual(args[args.index('--limit')+1],'5')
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

    def test_custom_install_exports_are_separate_executable_commands(self):
        root=Path(__file__).resolve().parents[1]
        script=(root/'install.sh').read_text()
        block=script.split('if [[ -n "$install_dir" ]]; then')[-1].split('\nfi')[0]
        with tempfile.TemporaryDirectory(prefix='autoq custom ') as td:
            cue=str(Path(td)/'cue-fighter')
            structure=str(Path(td)/'structure/.venv')
            env=dict(os.environ,cue=cue,structure=structure)
            output=subprocess.check_output(['bash','-eu','-c',block],env=env,text=True)
            lines=output.splitlines()
            self.assertEqual(len(lines),3)
            self.assertTrue(lines[1].startswith('export AUTOQ_CUE_FIGHTER_DIR='))
            self.assertTrue(lines[2].startswith('export AUTOQ_STRUCTURE_CLI='))
            commands='\n'.join(lines[1:])+'\nprintf "%s\\n" "$AUTOQ_CUE_FIGHTER_DIR" "$AUTOQ_STRUCTURE_CLI"'
            actual=subprocess.check_output(['bash','-eu','-c',commands],text=True).splitlines()
            self.assertEqual(actual,[cue,structure+'/bin/all-in-one-infer'])

    def test_custom_track_limit(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('vdjautoq.wizard.choose',side_effect=[1,0,0,5,0,0,0]), \
                 patch('vdjautoq.wizard.path_prompt',return_value=td), \
                 patch('vdjautoq.wizard.modern_ui.enabled',return_value=False), \
                 patch('builtins.input',side_effect=['4','37']):
                args=configure()
            self.assertEqual(args[args.index('--limit')+1],'37')

    def test_recommended_setup_keeps_safe_defaults(self):
        with tempfile.TemporaryDirectory() as td:
            with patch('vdjautoq.wizard.choose',side_effect=[0,0,0,0,0,0,0]), \
                 patch('vdjautoq.wizard.path_prompt',return_value=td), \
                 patch('vdjautoq.wizard.modern_ui.enabled',return_value=False), \
                 patch('builtins.input',return_value='8'):
                args=configure()
            self.assertEqual(args[args.index('--threads')+1],'8')
            self.assertEqual(args[args.index('--profile')+1],'autoq')
            self.assertIn('--accurate',args)
            self.assertEqual(args[args.index('--device')+1],'cpu')
            self.assertIn('--overwrite-cues',args)
            self.assertIn('--repair-tags',args)
            for flag in ('--in-place','--force'):
                self.assertNotIn(flag,args)

    def test_advanced_overwrite_choices_do_not_leak_into_recommended(self):
        with tempfile.TemporaryDirectory() as td:
            # Set overwrite/force/repair in advanced, then navigate back to setup.
            # Use question-driven choices instead of fragile positional navigation.
            visited=[]
            def pick(question,options,default=0):
                visited.append(question)
                if len(visited)>40: self.fail('Wizard navigation did not terminate')
                if question=='Settings':
                    return 1 if visited.count(question)==1 else 0
                if question=='Proceed?':
                    return 1 if visited.count(question)==1 else 0
                if visited.count('Proceed?')==1 and visited.count('Settings')==1:
                    return len(options)-1
                if question in ('Replace existing embedded cues?','Replace previously exported files?','Attempt lossless Markers2 envelope repair on staged copies?'):
                    return 1
                return 0
            with patch('vdjautoq.wizard.choose',side_effect=pick), \
                 patch('vdjautoq.wizard.path_prompt',return_value=td), \
                 patch('vdjautoq.wizard.modern_ui.enabled',return_value=False), \
                 patch('builtins.input',return_value='4'):
                args=configure()
            self.assertIn('--overwrite-cues',args)
            self.assertIn('--repair-tags',args)
            for flag in ('--force','--in-place'):
                self.assertNotIn(flag,args)

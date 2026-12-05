import subprocess
import unittest
from unittest.mock import patch
from vdjautoq import modern_ui
from vdjautoq.theme import WHITE, BLACK, RED, PROMPT_STYLE
from vdjautoq.wizard import expand_path

class ModernUITests(unittest.TestCase):
    def test_palette(self):
        self.assertEqual((WHITE, BLACK, RED), ("#ffffff", "#000000", "#e21221"))

    def test_path_expansion(self):
        with patch.dict("os.environ", {"HOME": "/tmp/My Home"}):
            self.assertEqual(expand_path('"$HOME/My Playlist"'), "/tmp/My Home/My Playlist")
        with self.assertRaises(ValueError):
            expand_path("/tmp/a\x1bb")

    def test_bootstrap_refuses_system_python(self):
        with patch.object(modern_ui.sys, "prefix", "/usr"), patch.object(modern_ui.sys, "base_prefix", "/usr"), patch.object(modern_ui.subprocess, "run") as run:
            with self.assertRaises(RuntimeError):
                modern_ui.install_ui()
            run.assert_not_called()

    def test_bootstrap_only_installs_ui(self):
        with patch.object(modern_ui.sys, "prefix", "/venv"), patch.object(modern_ui.sys, "base_prefix", "/usr"), patch.object(modern_ui.shutil, "which", return_value="/bin/uv"), patch.object(modern_ui.subprocess, "run") as run:
            self.assertEqual(modern_ui.install_ui(), 0)
            command = run.call_args.args[0]
            self.assertEqual(command[-len(modern_ui.UI_PACKAGES):], list(modern_ui.UI_PACKAGES))
            self.assertNotIn("--upgrade", command)

    def test_concise_error(self):
        error = subprocess.CalledProcessError(1, ["/tmp/cue-fighter", "write", "secret.mp3"])
        self.assertEqual(modern_ui.concise_error(error), "cue-fighter exited with status 1; inspect the engine log.")

    def test_white_menu_text_has_explicit_contrasting_background(self):
        for key in ("option", "frame.label", "menu"):
            self.assertIn("fg:#ffffff", PROMPT_STYLE[key])
            self.assertIn("bg:#000000", PROMPT_STYLE[key])
        self.assertIn("bg:#e21221", PROMPT_STYLE["selected"])
        self.assertEqual(PROMPT_STYLE["placeholder"], "")

    @unittest.skipUnless(modern_ui.available(), "optional UI dependencies required")
    def test_selection_receipt_uses_formatted_text(self):
        from prompt_toolkit.formatted_text import FormattedText
        with patch("prompt_toolkit.application.Application.run",return_value=0), patch("prompt_toolkit.print_formatted_text") as render:
            self.assertEqual(modern_ui.select_option("Profile",["AutoQ","Back"]),0)
            fragments=render.call_args.args[0]
            self.assertIsInstance(fragments,FormattedText)
            self.assertEqual("".join(text for _,text in fragments),"◆ Profile: AutoQ")

"""Optional terminal frontend. Plain prompts remain usable without extras."""
import os
import sys
import shutil
import subprocess
from pathlib import Path
from .theme import RED, WHITE, PROMPT_STYLE

UI_PACKAGES = ("prompt-toolkit>=3.0.48,<4", "rich>=13.9,<15", "mutagen>=1.47,<2")


def available():
    try:
        import prompt_toolkit
        import rich
    except ImportError:
        return False
    return True


def terminal_ok():
    size = shutil.get_terminal_size()
    return (sys.stdin.isatty() and sys.stdout.isatty()
            and os.getenv("TERM", "dumb") != "dumb"
            and "NO_COLOR" not in os.environ
            and size.columns >= 48 and size.lines >= 12)


def enabled():
    return terminal_ok() and available()


def install_ui():
    """Install only lightweight UI libraries, never upgrade AI packages."""
    if sys.prefix == sys.base_prefix:
        raise RuntimeError("UI dependencies require the managed virtual environment.")
    uv = shutil.which("uv") or str(Path.home()/".local/bin/uv")
    subprocess.run([uv, "pip", "install", "--python", sys.executable,
                    *UI_PACKAGES], check=True)
    return 0


def select_option(question, options, default=0):
    from prompt_toolkit.application import Application
    from prompt_toolkit.key_binding import KeyBindings
    from prompt_toolkit.layout import Layout, HSplit, Window
    from prompt_toolkit.layout.controls import FormattedTextControl
    from prompt_toolkit.styles import Style
    from prompt_toolkit import print_formatted_text
    from prompt_toolkit.formatted_text import FormattedText
    selected = default
    keys = KeyBindings()

    @keys.add("up")
    def up(event):
        nonlocal selected
        selected = (selected - 1) % len(options)

    @keys.add("down")
    @keys.add("tab")
    def down(event):
        nonlocal selected
        selected = (selected + 1) % len(options)

    @keys.add("enter")
    def accept(event):
        event.app.exit(result=selected)

    @keys.add("c-c")
    @keys.add("c-d")
    def cancel(event):
        event.app.exit(exception=KeyboardInterrupt())

    def render():
        fragments=[]
        for i,item in enumerate(options):
            active=i==selected
            fragments.extend([
                (RED if active else WHITE, "› ● " if active else "  ○ "),
                (WHITE, item),
            ])
            if i<len(options)-1: fragments.append(("", "\n"))
        return FormattedText(fragments)

    # No background fill, reverse video, or cursor-line highlighting.
    # Keep the terminal's own background; the banner retains its black backing.
    options_window = Window(FormattedTextControl(render, focusable=True, show_cursor=False), height=len(options), dont_extend_height=True, always_hide_cursor=True)
    root = HSplit([
        Window(FormattedTextControl(FormattedText([(RED, "◆ "), (WHITE, question)])), height=1, dont_extend_height=True),
        Window(height=1),
        options_window,
        Window(height=1),
        Window(FormattedTextControl("  ↑/↓ Select · Enter Confirm · Ctrl+C Cancel"), height=1, dont_extend_height=True),
    ], height=len(options)+4)
    app = Application(layout=Layout(root, focused_element=options_window), key_bindings=keys, full_screen=False,
                      erase_when_done=True, style=Style.from_dict({}), include_default_pygments_style=False)
    index = app.run()
    # Keep the transcript compact: only meaningful choices, no navigation receipts.
    if not options[index].startswith("← Back") and options[index] not in ("Enter folder", "Choose folder", "Enter CPU thread count", "Enter number"):
        print_formatted_text(FormattedText([(RED, "◆ "), ("", question.rstrip("?") + ": " + options[index])]))
    return index


def directory_input(question, example, expand, default=None, existing=False):
    from prompt_toolkit import PromptSession
    from prompt_toolkit.formatted_text import FormattedText
    from prompt_toolkit.completion import Completer, Completion
    from prompt_toolkit.validation import Validator, ValidationError
    from prompt_toolkit.styles import Style
    from rich.console import Console
    from rich.text import Text

    class Directories(Completer):
        def get_completions(self, document, complete_event):
            raw = document.text_before_cursor
            try:
                value = expand(raw) if raw else str(Path.home()) + "/"
                parent = Path(value) if raw.endswith("/") or not raw else Path(value).parent
                prefix = "" if raw.endswith("/") or not raw else Path(value).name
                for entry in sorted(parent.iterdir(), key=lambda p:p.name.casefold()):
                    if entry.is_dir() and entry.name.casefold().startswith(prefix.casefold()):
                        # Escape dollar signs by preserving the typed prefix where
                        # possible; literal dollar-containing completions are skipped.
                        if "$" in str(entry) or "\n" in str(entry):
                            continue
                        yield Completion(str(entry) + "/", start_position=-len(raw))
            except (OSError, ValueError, RuntimeError):
                return

    class PathValidator(Validator):
        def validate(self, document):
            try:
                value = expand(document.text)
                if existing and (not value or not Path(value).is_dir()):
                    raise ValueError("Enter an existing music folder.")
            except (OSError, ValueError, RuntimeError) as exc:
                raise ValidationError(message=str(exc), cursor_position=len(document.text))

    console = Console()
    console.print(Text("◆ " + question, style="bold " + RED))
    console.print("  Tab: complete · Spaces, ~ and $HOME supported", style="dim")
    initial = default if default is not None else "$HOME/Music/"
    value = PromptSession().prompt("  › ", default=initial, placeholder=FormattedText([("class:placeholder", "e.g. " + example)]),
                           completer=Directories(), complete_while_typing=False,
                           validator=PathValidator(), validate_while_typing=False,
                           style=Style.from_dict(PROMPT_STYLE))
    return expand(value)


def review_configuration(rows, command, show_command=True):
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    table = Table.grid(padding=(0, 2))
    table.add_column(style="bold")
    table.add_column()
    for label, value in rows:
        table.add_row(Text(label), Text(str(value)))
    console = Console()
    console.print(Panel(table, title="Ready to run", border_style=RED))
    if show_command: console.print(Text(command, style="dim"))


def concise_error(exc):
    if isinstance(exc, subprocess.CalledProcessError):
        executable = Path(str(exc.cmd[0])).name if isinstance(exc.cmd, (list, tuple)) else "engine"
        return f"{executable} exited with status {exc.returncode}; inspect the engine log."
    return str(exc)


def summary(ok, skipped, failed, elapsed, destination, preview):
    from rich.console import Console
    from rich.table import Table
    from rich.panel import Panel
    from rich.text import Text
    table = Table.grid(padding=(0, 2))
    for label, value in (("Successful", ok), ("Skipped", skipped), ("Failed", failed),
                         ("Elapsed", f"{elapsed:.1f}s"), ("Analysis" if preview else "Output", destination)):
        table.add_row(Text(label, style="bold"), Text(str(value)))
    Console().print(Panel(table, title="Batch complete", border_style=RED))

def batch_progress(total):
    """A context manager; live terminal rendering only when explicitly enabled."""
    from rich.progress import Progress, TextColumn, BarColumn, MofNCompleteColumn, TimeElapsedColumn, TimeRemainingColumn
    from rich.text import Text
    class Batch:
        def __enter__(self):
            self.progress=Progress(TextColumn("{task.description}"),BarColumn(complete_style=RED,finished_style=RED),MofNCompleteColumn(),TimeElapsedColumn(),TimeRemainingColumn())
            self.progress.start()
            self.task=self.progress.add_task("Preparing",total=total)
            return self
        def stage(self, name):
            from rich.markup import escape
            self.progress.update(self.task,description=escape(str(name)))
        def completed(self, count):
            self.progress.update(self.task,completed=count)
        def __exit__(self,*exc):
            self.progress.stop()
    return Batch()

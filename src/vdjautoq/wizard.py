"""Laravel-inspired terminal prompts, with plain-text fallback."""
import os
import re
import shlex
import shutil
import sys
import termios
import tty
from pathlib import Path
from . import __version__
from .theme import ANSI_WHITE, ANSI_BLACK_BG, ANSI_RED, RESET, BANNER_COLORS

def fancy():
    return (sys.stdin.isatty() and sys.stdout.isatty()
            and os.getenv("TERM","dumb") != "dumb"
            and "NO_COLOR" not in os.environ)

def banner():
    if fancy() and shutil.get_terminal_size().columns >= 55:
        lines = [
            "██╗   ██╗██████╗      ██╗ █████╗ ██╗   ██╗████████╗ ██████╗  ██████╗ ",
            "██║   ██║██╔══██╗     ██║██╔══██╗██║   ██║╚══██╔══╝██╔═══██╗██╔═══██╗",
            "██║   ██║██║  ██║     ██║███████║██║   ██║   ██║   ██║   ██║██║   ██║",
            "╚██╗ ██╔╝██║  ██║██   ██║██╔══██║██║   ██║   ██║   ██║   ██║██║▄▄ ██║",
            " ╚████╔╝ ██████╔╝╚█████╔╝██║  ██║╚██████╔╝   ██║   ╚██████╔╝╚██████╔╝",
            "  ╚═══╝  ╚═════╝  ╚════╝ ╚═╝  ╚═╝ ╚═════╝    ╚═╝    ╚═════╝  ╚══▀▀═╝ "]
        if shutil.get_terminal_size().columns > max(map(len,lines)):
            for line,color in zip(lines,BANNER_COLORS):
                print(f"{ANSI_BLACK_BG}{color}{line}{RESET}")
        else:
            print("VDJAutoQ")
    else:
        print("VDJAutoQ")
    print(f"v{__version__} · Local AI hot cues\n")

def read_key(fd):
    key=os.read(fd,1)
    if key == b"\x1b":
        import select
        seq=b""
        for _ in range(2):
            if not select.select([fd],[],[],0.08)[0]:
                break
            seq+=os.read(fd,1)
        return {b"[A":"up",b"[B":"down",b"OA":"up",b"OB":"down"}.get(seq,"")
    return {b"\r":"enter",b"\n":"enter",b"\x03":"cancel",b"\x04":"cancel",b"":"cancel",b"k":"up",b"j":"down",b"\t":"down"}.get(key,"")

NAVIGATION_FOOTER = "  ↑/↓ Navigate · Enter Select · Ctrl+C Cancel"

def menu_fits(prompt, options, columns, lines):
    # Reserve a spare column to prevent terminal autowrap at the right edge.
    width=max(len(prompt)+6,max(map(len,options))+8,len(NAVIGATION_FOOTER))
    return columns>width and lines>=len(options)+4

def choose(prompt, options, default=0):
    # Numbered fallback remains accessible in basic terminals and tests.
    if not fancy() or not menu_fits(prompt, options, *shutil.get_terminal_size()):
        print(prompt)
        for i, option in enumerate(options, 1):
            print(f"  {i}. {option}" + (" (default)" if i == default+1 else ""))
        while True:
            answer=input("> ").strip()
            if not answer: return default
            if answer.isdigit() and 1<=int(answer)<=len(options): return int(answer)-1
            print("Choose a listed number.")
    fd=sys.stdin.fileno()
    old=termios.tcgetattr(fd)
    current=default
    width=max(len(prompt)+4,max(map(len,options))+5)
    count=len(options)+3
    try:
        tty.setcbreak(fd)
        sys.stdout.write("\033[?25l")
        first=True
        while True:
            if not first: sys.stdout.write(f"\033[{count}A")
            first=False
            rows=["╭─ "+prompt+" "+"─"*max(0,width-len(prompt)-4)+"╮"]
            for i, option in enumerate(options):
                mark="› ●" if i==current else "  ○"
                color=ANSI_RED if i==current else ANSI_WHITE
                rows.append("│ "+color+mark+" "+option+RESET+" "*(width-len(option)-5)+"│")
            rows+=["╰"+"─"*width+"╯",NAVIGATION_FOOTER]
            for row in rows: sys.stdout.write("\r\033[2K"+row+"\n")
            sys.stdout.flush()
            key=read_key(fd)
            if key=="up": current=(current-1)%len(options)
            elif key=="down": current=(current+1)%len(options)
            elif key=="cancel": raise KeyboardInterrupt
            elif key=="enter":
                sys.stdout.write(f"\033[{count}A")
                for _ in range(count): sys.stdout.write("\r\033[2K\n")
                sys.stdout.write(f"\033[{count}A\r\033[2K{ANSI_RED}◆{RESET} {prompt}: {options[current]}\n")
                return current
    finally:
        termios.tcsetattr(fd,termios.TCSADRAIN,old)
        sys.stdout.write("\033[?25h")
        sys.stdout.flush()

def number(prompt, default, low, high=None):
    while True:
        value=input(f"{prompt} [{default}]: ").strip()
        if not value: return default
        if value.isdigit() and int(value)>=low and (high is None or int(value)<=high): return int(value)
        print("Invalid number.")

def path_prompt(prompt, example, default=None):
    hint=f"e.g. {example}" if default is None else f"default: {default}"
    print("  Spaces are allowed; no quotes needed. Supports ~, $HOME and ${VAR}.")
    while True:
        value=input(f"{prompt} ({hint}): ").strip()
        if not value:
            return default
        # Accept copied shell-style outer quotes, but do not parse or execute shell syntax.
        if len(value)>=2 and value[0] in ("'", '"') and value[-1]==value[0]:
            value=value[1:-1]
        if not value:
            print("Enter a nonempty path, or press Enter without quotes.")
            continue
        unknown=[]
        def expand(match):
            name=match.group(1) or match.group(2)
            if name not in os.environ:
                unknown.append(name)
                return match.group(0)
            return os.environ[name]
        value=re.sub(r'\$\{([A-Za-z_][A-Za-z0-9_]*)\}|\$([A-Za-z_][A-Za-z0-9_]*)',expand,value)
        if unknown:
            print("Undefined environment variable: "+", ".join(dict.fromkeys(unknown)))
            continue
        if not value:
            print("The expanded path is empty.")
            continue
        try:
            return str(Path(value).expanduser())
        except (RuntimeError, ValueError) as exc:
            print(f"Invalid path: {exc}")

def wizard():
    banner()
    action=choose("What would you like to do?",["Prepare music","Preview cues only","Check dependencies","Check for updates","Update software","Exit"])
    if action>=2:
        return [["--doctor"],["--check-update"],["--update"],None][action-2]
    while True:
        value=path_prompt("Music folder","$HOME/Music/My Playlist")
        if value and Path(value).is_dir():
            source=Path(value).resolve()
            break
        print("Enter an existing music folder.")
    args=[str(source)]
    profiles=["autoq","native","structure","hybrid"]
    profile=profiles[choose("Which cue profile?",["AutoQ — fixed eight-pad layout","Native — Cue Fighter","Structure — All-In-One","Hybrid — combined candidates"])]
    args+=["--profile",profile]
    if profile!="autoq":
        methods=["balanced","musical","chronological"]
        args+=["--selection",methods[choose("Candidate selection",["Balanced — whole-song coverage","Musical — weighted evidence","Chronological — first candidates"])]]
        args+=["--max-profile-cues",str(number("Maximum cues (1–16)",8,1,16))]
    args+=["--threads",str(number("CPU threads (1–16)",4,1,16)),"--limit",str(number("Track limit (0 = all)",0,0))]
    if action==1:
        args+=["--preview"]
    else:
        destination=path_prompt("Output folder","$HOME/Music/My Playlist - AutoCued")
        if destination: args+=["--output",destination]
        else: print("Using automatic separate output folder.")
    mode=choose("Terminal output",["Normal","Verbose","Quiet"])
    if mode: args+=["--verbose" if mode==1 else "--quiet"]
    print("\n"+shlex.join(["autoq",*args]))
    return args if choose("Proceed?",["No","Yes"])==1 else None

"""Dependency-free interactive launcher; direct CLI remains scriptable."""
import shlex
from pathlib import Path

def choose(prompt, options, default=0):
    print(prompt)
    for i, option in enumerate(options, 1):
        print(f"  {i}. {option}" + (" (default)" if i == default+1 else ""))
    while True:
        answer = input("> ").strip()
        if not answer:
            return default
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return int(answer)-1
        print("Choose a listed number.")

def number(prompt, default, low, high=None):
    while True:
        value = input(f"{prompt} [{default}]: ").strip()
        if not value:
            return default
        if value.isdigit() and int(value)>=low and (high is None or int(value)<=high):
            return int(value)
        print("Invalid number.")

def wizard():
    print("\nVDJAutoQ | Interactive setup\n")
    action = choose("Action", ["Prepare music", "Preview cues only", "Check dependencies", "Check for updates", "Update software", "Exit"])
    if action >= 2:
        return [ ["--doctor"], ["--check-update"], ["--update"], None ][action-2]
    while True:
        source = Path(input("Music folder: ").strip()).expanduser()
        if source.is_dir():
            break
        print("Folder not found.")
    args = [str(source)]
    profiles = ["autoq", "native", "structure", "hybrid"]
    profile = profiles[choose("Cue profile", profiles)]
    args += ["--profile", profile]
    if profile != "autoq":
        methods = ["balanced", "musical", "chronological"]
        args += ["--selection", methods[choose("Candidate selection", methods)]]
        args += ["--max-profile-cues", str(number("Maximum cues",8,1,16))]
    args += ["--threads",str(number("CPU threads",4,1,16)), "--limit",str(number("Track limit (0 = all)",0,0))]
    if action == 1:
        args += ["--preview"]
    else:
        destination = input("Output folder (Enter for separate automatic folder): ").strip()
        if destination:
            args += ["--output",destination]
    mode = choose("Terminal output",["Normal","Verbose","Quiet"])
    if mode:
        args += ["--verbose" if mode == 1 else "--quiet"]
    print("\n" + shlex.join(["autoq",*args]))
    return args if choose("Proceed?",["No","Yes"]) == 1 else None

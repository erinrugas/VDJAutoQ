#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
if [[ ${1:-} != --accept-noncommercial-models ]]; then
  echo 'All-In-One weights have noncommercial terms. Review THIRD_PARTY.md, then rerun with --accept-noncommercial-models.'; exit 2
fi
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
missing=()
for cmd in uv git cargo ffmpeg ffprobe; do command -v "$cmd" >/dev/null || missing+=("$cmd"); done
if (("${#missing[@]}")); then
  echo "Missing prerequisites: ${missing[*]}"
  # Read distro identifiers as data, not shell code.
  family=$(awk -F= '$1=="ID" || $1=="ID_LIKE" {gsub(/"/,"",$2); printf "%s ",$2}' /etc/os-release 2>/dev/null || true)
  case " $family " in
    *" arch "*) echo 'Arch/CachyOS: sudo pacman -S --needed git rust ffmpeg base-devel pkgconf openssl' ;;
    *" debian "*|*" ubuntu "*) echo 'Debian/Ubuntu: sudo apt install git cargo rustc ffmpeg build-essential pkg-config libssl-dev' ;;
    *" fedora "*) echo 'Fedora: sudo dnf install git cargo rust ffmpeg gcc pkgconf-pkg-config openssl-devel (FFmpeg availability depends on configured repositories)' ;;
    *" suse "*|*" opensuse "*|*" opensuse-tumbleweed "*|*" opensuse-leap "*) echo 'openSUSE: sudo zypper install git cargo rust ffmpeg gcc pkg-config libopenssl-devel' ;;
    *) echo 'Install Git, Rust/Cargo, FFmpeg and build tools using your distribution package manager.' ;;
  esac
  echo 'Install uv using its official instructions: https://docs.astral.sh/uv/getting-started/installation/'
  echo 'Rerun this installer after installing prerequisites. No privileged commands were executed.'
  exit 1
fi
beat="$HOME/VirtualDJ-AutoCue/.venv"
structure="$HOME/AutoCue-Structure/.venv"
cue="$HOME/cue-fighter"
if [[ ! -d "$cue" ]]; then git clone https://github.com/monomadic/cue-fighter.git "$cue"; fi
if [[ ! -x "$cue/target/release/cue-fighter" ]]; then (cd "$cue" && cargo build --release --locked); fi
if [[ ! -x "$beat/bin/python" ]]; then mkdir -p "$(dirname "$beat")"; uv venv --python 3.12 "$beat"; fi
if ! "$beat/bin/python" -c 'import torch, soundfile; from beat_this.inference import File2Beats'; then
  uv pip install --python "$beat/bin/python" torch torchaudio --index-url https://download.pytorch.org/whl/cpu
  uv pip install --python "$beat/bin/python" 'beat-this==1.1.0' soundfile
fi
if [[ ! -x "$structure/bin/all-in-one-infer" ]]; then
  mkdir -p "$(dirname "$structure")"
  if [[ ! -x "$structure/bin/python" ]]; then uv venv --python 3.12 "$structure"; fi
  uv pip install --python "$structure/bin/python" torch --index-url https://download.pytorch.org/whl/cpu
  uv pip install --python "$structure/bin/python" 'all-in-one-infer @ git+https://github.com/openmirlab/all-in-one-infer.git'
fi
uv pip install --python "$beat/bin/python" ".[ui]"
mkdir -p "$HOME/.local/bin"
if [[ -e "$HOME/.local/bin/autoq" || -L "$HOME/.local/bin/autoq" ]]; then
  [[ $(readlink "$HOME/.local/bin/autoq" || true) == "$beat/bin/autoq" ]] || { echo 'Existing autoq command not overwritten'; exit 1; }
else ln -s "$beat/bin/autoq" "$HOME/.local/bin/autoq"; fi
"$HOME/.local/bin/autoq" --doctor
printf '\nInstalled. If autoq is not on PATH, run: export PATH="$HOME/.local/bin:$PATH"\n'

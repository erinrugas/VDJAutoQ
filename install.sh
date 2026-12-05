#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "${BASH_SOURCE[0]}")"
accept=0
check_only=0
install_deps=0
install_dir=""
while (($#)); do
  case "$1" in
    --help|-h) echo 'Usage: ./install.sh --accept-noncommercial-models [--check-only] [--install-system-deps | --skip-system-deps] [--install-dir PATH] [--verbose]'; exit 0 ;;
    --accept-noncommercial-models) accept=1 ;;
    --check-only) check_only=1 ;;
    --install-system-deps) install_deps=1 ;;
    --skip-system-deps) install_deps=0 ;;
    --verbose) set -x ;;
    --install-dir) shift; [[ $# -gt 0 && -n "$1" ]] || { echo 'Missing install directory'; exit 2; }; install_dir=$1 ;;
    *) echo "Unknown option: $1"; exit 2 ;;
  esac
  shift
done
if (( !accept && !check_only )); then
  echo 'All-In-One weights have noncommercial terms. Review THIRD_PARTY.md, then rerun with --accept-noncommercial-models.'; exit 2
fi
export PATH="$HOME/.local/bin:$HOME/.cargo/bin:$PATH"
# Allow a fixture path for offline distro detection tests.
family=$(awk -F= '$1=="ID" || $1=="ID_LIKE" {gsub(/"/,"",$2); printf "%s ",$2}' "${AUTOQ_OS_RELEASE:-/etc/os-release}" 2>/dev/null || true)
packages=()
case " $family " in
  *" arch "*|*" cachyos "*) manager=pacman; packages=(git rust ffmpeg base-devel pkgconf openssl); command_line=(pacman -S --needed "${packages[@]}") ;;
  *" debian "*|*" ubuntu "*) manager=apt; packages=(git cargo rustc ffmpeg build-essential pkg-config libssl-dev); command_line=(apt install "${packages[@]}") ;;
  *" fedora "*) manager=dnf; packages=(git cargo rust ffmpeg gcc pkgconf-pkg-config openssl-devel); command_line=(dnf install "${packages[@]}") ;;
  *" suse "*|*" opensuse "*|*" opensuse-tumbleweed "*|*" opensuse-leap "*) manager=zypper; packages=(git cargo rust ffmpeg gcc pkg-config libopenssl-devel); command_line=(zypper install "${packages[@]}") ;;
  *) manager=unknown; command_line=() ;;
esac
echo "Detected package manager: $manager"
missing=()
for cmd in uv git cargo ffmpeg ffprobe; do command -v "$cmd" >/dev/null || missing+=("$cmd"); done
if (("${#missing[@]}")); then
  echo "Missing prerequisites: ${missing[*]}"
  if (("${#command_line[@]}")); then printf 'Suggested command: sudo'; printf ' %q' "${command_line[@]}"; printf '\n'; fi
  echo 'Install uv using https://docs.astral.sh/uv/getting-started/installation/'
  if ((install_deps && !check_only)) && [[ "$manager" != unknown ]]; then
    command -v "$manager" >/dev/null || { echo 'Detected package manager unavailable'; exit 1; }
    read -r -p 'Run the suggested privileged package installation? [y/N] ' answer
    if [[ "$answer" == y || "$answer" == Y ]]; then sudo "${command_line[@]}"; fi
    for cmd in "${missing[@]}"; do command -v "$cmd" >/dev/null || { echo "Still missing $cmd"; exit 1; }; done
  else exit 1
  fi
fi
if ((check_only)); then echo 'Prerequisite check passed; no changes made.'; exit 0; fi
if [[ -n "$install_dir" ]]; then
  mkdir -p -- "$install_dir"
  install_dir=$(cd -- "$install_dir" && pwd -P)
  beat="$install_dir/beat/.venv"
  structure="$install_dir/structure/.venv"
  cue="$install_dir/cue-fighter"
else
  beat="$HOME/VirtualDJ-AutoCue/.venv"
  structure="$HOME/AutoCue-Structure/.venv"
  cue="$HOME/cue-fighter"
fi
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
if [[ -n "$install_dir" ]]; then
  printf 'For custom installation, export these variables before using autoq:\\n'
  printf 'export AUTOQ_CUE_FIGHTER_DIR=%q\\n' "$cue"
  printf 'export AUTOQ_STRUCTURE_CLI=%q\\n' "$structure/bin/all-in-one-infer"
fi
AUTOQ_CUE_FIGHTER_DIR="$cue" AUTOQ_STRUCTURE_CLI="$structure/bin/all-in-one-infer" "$HOME/.local/bin/autoq" --doctor
printf '\nInstalled. If autoq is not on PATH, run: export PATH="$HOME/.local/bin:$PATH"\n'

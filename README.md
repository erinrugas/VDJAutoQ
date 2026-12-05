# VDJAutoQ

Local AI-assisted hot cue generation for VirtualDJ. A hobby project, currently experimental. No subscription, custom training or background service. Not affiliated with VirtualDJ.

## Install (Linux, Python 3.12)

System prerequisites: uv, git, Rust/Cargo, FFmpeg/ffprobe and build tools. On Arch/CachyOS install missing system tools with `sudo pacman -S --needed git rust ffmpeg base-devel` and install uv using https://docs.astral.sh/uv/getting-started/installation/ if needed. Review [third-party terms](THIRD_PARTY.md) before installing; Cue Fighter has no explicit visible upstream license and model weights may restrict use.

From this repository's root:

```sh
bash install.sh --accept-noncommercial-models
```

The installer reuses existing `~/VirtualDJ-AutoCue/.venv`, `~/AutoCue-Structure/.venv` and `~/cue-fighter` installations or attempts to install missing ones. It does not upgrade existing upstream checkouts. New dependency installation requires network access and may download large model files. Upstream installation on a fresh machine has not been end-to-end verified. Add `~/.local/bin` to PATH if needed (`fish_add_path ~/.local/bin` in fish, or `export PATH="$HOME/.local/bin:$PATH"` in bash/zsh).

## Usage

```sh
autoq --doctor
autoq --version
autoq "$HOME/Music/2026 - Downloaded" --output "$HOME/Music/2026 - AutoCued-Test" --limit 5 --threads 4
autoq "$HOME/Music/2026 - Downloaded" --output "$HOME/Music/2026 - AutoCued" --limit 0 --threads 4
```

Default output is a sibling folder with ` - AutoCued` appended. Default limit is unlimited; default thread configuration is four (not an OS-enforced CPU cap). Use `--preview` to generate JSON evidence only. Source and output must be non-overlapping directories. Processes MP3 files recursively, preserving relative filenames. Existing outputs are skipped; the limit counts selected inputs, including skipped files. Use a new output directory for a clean rerun. Ctrl+C stops processing; rerunning skips completed exports. `--help` lists dependency and cache path overrides. The cache defaults to `~/AutoCue-V9-Cache`; previous compatible v6 caches may be reused. Remove or change the cache path when testing different model versions.

### Command-line parameters

| Parameter | Description |
| --- | --- |
| `source` | Music folder; recursively scans MP3 files. Required for analysis. |
| `--output PATH` | Separate export directory; defaults to a sibling named after the source with ` - AutoCued` appended. |
| `--limit N` | Select the first N sorted inputs, including already exported files. Zero (default) means unlimited. |
| `--threads N` | Configure 1–16 CPU threads; default 4. Not a hard OS resource limit. |
| `--preview` | Save analysis and cue evidence in the cache without exporting MP3s. |
| `-v`, `--verbose` | Show detailed engine output, cue timestamps and export paths. |
| `-q`, `--quiet` | Suppress per-track progress; keep summary and errors. Cannot combine with verbose. |
| `--cache-dir PATH` | Override analysis cache and diagnostic log location; default `~/AutoCue-V9-Cache`, or `AUTOQ_CACHE_DIR`. |
| `--cue-fighter-dir PATH` | Override Cue Fighter checkout; default `~/cue-fighter`, or `AUTOQ_CUE_FIGHTER_DIR`. |
| `--structure-cli PATH` | Override All-In-One executable; default `~/AutoCue-Structure/.venv/bin/all-in-one-infer`, or `AUTOQ_STRUCTURE_CLI`. |
| `--doctor` | Check local dependencies without processing songs. |
| `--version` | Display installed version. |
| `-h`, `--help` | Show CLI usage and options. |
| `--check-update` | Check published releases without installing. |
| `--update` | Install a newer published wrapper wheel; does not update AI engines. |
| `--pre` | Include pre-releases with update/check-update. Existing pre-release installations already include these. |

Default output reports the track number, name, cue count, elapsed time and verified audio status. In default and quiet modes, child engine logs and Python inference output are captured in `<cache-dir>/<audio-sha256>/engine.log` (replaced on each analysis attempt); native library messages may still appear. In verbose mode engine output is shown directly rather than fully captured. Errors always remain visible. Output mode flags are intended for analysis, not updater or doctor commands.

```sh
autoq ~/Music/MyPlaylist --limit 5
autoq ~/Music/MyPlaylist --limit 5 --verbose
autoq ~/Music/MyPlaylist --quiet
autoq ~/Music/MyPlaylist --preview --verbose
```

## Pipeline

CUE-DETR through Cue Fighter proposes positions (labels are heuristic), All-In-One supplies functional structure, and Beat This! supplies downbeats. The wrapper uses deterministic fusion rules, not a trained final classifier. It may leave slots empty or misclassify sections; do not assume agreement means accuracy. No model is trained by user corrections. The eight-pad target is Mix In (green), Build (yellow), Drop 1 (red), Breakdown (blue), Build 2 (orange), Drop 2 (red), Mix Out (purple), End (gray; last detected downbeat, not EOF).

The writer replaces Serato cue entries on a temporary copy only. FFmpeg hashes decoded PCM before and after; mismatches reject the export. No audio re-encoding is performed. A 320 kbps source stays at its original quality. Other tag preservation depends on the writer; competing cue tags may still exist. Source files and VirtualDJ XML are not modified. Output files are published atomically without overwriting, on filesystems supporting hard links. Enable reading Serato markers in VirtualDJ and import the new output folder; existing database entries may cache old cues. MP3 only in this release. First use may need network access for model downloads and uv dependencies.

## Development

Run offline unit tests from the repository root:

```sh
PYTHONPATH=src python -m unittest discover -s tests -v
```

Tests cover CLI and selector logic, not actual inference or VirtualDJ import. Do not commit music, personal databases, analysis caches or model files. Contributions and forks welcome. See THIRD_PARTY.md before redistributing dependencies. MIT proposed for the wrapper; repository owner should confirm before publishing.

## Updating and releases

Install GitHub CLI (`sudo pacman -S --needed github-cli` on Arch/CachyOS) and run `gh auth login` if needed. The updater uses GitHub Releases from `erinrugas/VDJAutoQ`; forks should change `REPOSITORY` in `src/vdjautoq/update.py` to their own trusted upstream before distributing their builds.

```sh
autoq --check-update
autoq --update
autoq --update --pre
```

Stable installations see stable releases only by default; installed alpha, beta or RC versions also see pre-releases. `--pre` opts in from stable. The updater never downgrades, only installs the matching published universal wheel into the current virtual environment using uv, and never updates AI engines or music. Private repositories require an authenticated GitHub account with access. No automatic background update checks. If the installation was made before updater support, reinstall the wrapper once from the merged source with `uv pip install --python "$HOME/VirtualDJ-AutoCue/.venv/bin/python" .`.

### Maintainer release policy

Open a feature branch and pull request to `main` for every change. No release is needed for documentation-only or unreleased development changes; keep the package version unchanged. When ready to release, include a new, higher PEP 440 version in `pyproject.toml` and a changelog entry in the PR. Merging a version change triggers the release workflow, which tests and builds a wheel and source distribution, then publishes a matching GitHub tag/release. Alpha (`0.9.0a2`), beta (`0.9.0b1`) and RC (`0.9.0rc1`) publish as pre-releases; stable (`0.9.0`) publishes as a regular release. Use Actions → Automated Release → Run workflow on main to retry if necessary. Existing releases are never overwritten. Configure the main branch ruleset separately in GitHub Settings; require PRs and the `unit` status check, with no direct-push bypass. Automated tests cover the wrapper, not full audio inference.

For initial GitHub setup, branch protection, and versioning, see [MAINTAINERS.md](MAINTAINERS.md).

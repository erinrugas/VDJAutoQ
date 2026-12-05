# VDJAutoQ

**Spend less time setting hot cues and more time mixing.**

VDJAutoQ is a local, AI-assisted hot cue generator for VirtualDJ. It analyzes MP3 files and saves new copies with embedded hot cues by default. Experimental in-place processing requires explicit selection and retains original backups.

A personal hobby project, currently in alpha. No subscription, manual model training or background service required. Not affiliated with VirtualDJ.

[![Tests](https://github.com/erinrugas/VDJAutoQ/actions/workflows/tests.yml/badge.svg)](https://github.com/erinrugas/VDJAutoQ/actions/workflows/tests.yml)
[![Release](https://img.shields.io/github/v/release/erinrugas/VDJAutoQ?include_prereleases)](https://github.com/erinrugas/VDJAutoQ/releases)
[![License: MIT](https://img.shields.io/badge/wrapper-MIT-blue.svg)](LICENSE)

[Installation](#installation) · [Quick start](#quick-start) · [Command reference](#command-reference) · [Updating](#updating) · [Troubleshooting](#troubleshooting) · [Contributing](#contributing)

## Features

- Automatic MP3 hot cues using three pretrained music-analysis models.
- Up to eight named, color-coded hot cues per track.
- Batch processing with no software-imposed song limit.
- Original filenames, relative folder structure and decoded audio quality preserved.
- Separate output folder by default; existing exports and embedded Serato markers are protected unless explicitly authorized.
- Cached analysis, resumable processing and configurable CPU threads.
- Simple terminal output, with verbose and quiet modes.
- Built-in update checker and updater.

> **Alpha software:** Cue placement is experimental. Some musical sections may be mislabeled or missing. Review the results before using them in a live set.

## Installation

Currently intended for Linux with Python 3.12. Developed on CachyOS. Other distributions and fresh installations have not been fully tested.

### 1. Install prerequisites

On Arch Linux / CachyOS, install any missing system tools:

```bash
sudo pacman -S --needed git rust ffmpeg base-devel github-cli
```

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) if you do not already have it.

### 2. Install VDJAutoQ

```bash
git clone https://github.com/erinrugas/VDJAutoQ.git
cd VDJAutoQ
```

Read [third-party terms](THIRD_PARTY.md) first. All-In-One model weights have noncommercial restrictions, and Cue Fighter does not have an explicit visible upstream license.

If you accept the applicable terms:

```bash
bash install.sh --accept-noncommercial-models
```

The installer reuses existing compatible AI installations or attempts to install missing dependencies. It does not update existing upstream checkouts. Initial setup and first analysis may download large model files.

### 3. Verify installation

```bash
autoq --version
autoq --doctor
```

If the command is not found, add the local binary directory to your PATH:

- Fish: `fish_add_path ~/.local/bin`
- Bash/Zsh: `export PATH="$HOME/.local/bin:$PATH"` (add to your shell configuration to persist it).

## Interactive mode

The optional enhanced terminal UI uses Prompt Toolkit and Rich with the white, black and red VDJAutoQ theme, prefilled editable `$HOME/Music/` paths, Tab completion and a readable configuration review. Fresh installations include these libraries. When upgrading from alpha.6 (whose updater does not install dependencies), accept the first-launch installation prompt or run `autoq --install-ui`. This installs lightweight UI and metadata libraries in the existing virtual environment. Without them, the existing terminal wizard remains usable. The wizard supports selectable Back actions, including before numeric and folder input. Previously entered answers are retained; the confirmation menu also allows a full restart.

Run `autoq` without arguments in a terminal, or `autoq --interactive`, for a Laravel-inspired arrow-key menu. Use ↑/↓ and Enter to select, or Ctrl+C to cancel. Basic terminals and `NO_COLOR` use numbered prompts instead. Enhanced directory prompts prefill `$HOME/Music/` or the previous answer and accept `~`, `$HOME`, `$VAR` and `${VAR}` for defined environment variables. Spaces are allowed: type `$HOME/Music/My Playlist` without quotes. Matching outer quotes are also accepted for pasted paths. Undefined variables prompt you to try again. No shell commands are executed. Choose Automatic folder to use the default separate output path. Direct shell commands still require quoting paths containing spaces. Choose music preparation, preview, dependency checks or updates. Recommended setup asks for the source folder, CPU threads, track limit and output location, using the AutoQ profile, accurate mode, CPU and safe separate-copy defaults. Advanced setup exposes alternative profiles, selection, cue limits, accelerator, in-place, overwrite, tag repair, batching and logging. Run is selected by default on the final review; potentially destructive settings still require explicit selection. Advanced review also displays the equivalent command. Direct flags remain available for scripting.

## Quick start

### Try five tracks first

```bash
autoq "$HOME/Music/MyPlaylist" --limit 5
```

### Process an entire folder

```bash
autoq "$HOME/Music/MyPlaylist"
```

By default, VDJAutoQ recursively finds MP3 files, processes one song at a time with a four-thread configuration, and saves the results to a sibling folder:

```text
Music/
├── MyPlaylist/                # Original music (untouched)
│   └── Track.mp3
└── MyPlaylist - AutoCued/      # Copies with hot cues
    └── Track.mp3
```

Open the output folder in VirtualDJ and load a processed track. Ensure reading Serato markers is enabled in VirtualDJ. Existing database entries can retain older cues, so use a fresh output folder when testing changes.

### Choose your own output folder

```bash
autoq "$HOME/Music/MyPlaylist" \
  --output "$HOME/Music/Ready to DJ" \
  --limit 5 --threads 4
```

### Preview without exporting

```bash
autoq "$HOME/Music/MyPlaylist" --limit 5 --preview --verbose
```

Preview saves cue predictions and supporting evidence as JSON in the analysis cache, without writing MP3 copies.

## Command reference

```text
autoq SOURCE [options]
autoq --help
```

### Music processing

| Option | Default | What it does |
| --- | --- | --- |
| `SOURCE` | Required | Folder containing your music. Subfolders are scanned automatically. |
| `--output PATH` | Source name + ` - AutoCued` | Choose where processed copies are saved. |
| `--limit N` | `0` (unlimited) | Select the first N sorted MP3 files. Already exported files count toward the limit. |
| `--threads N` | `4` | Configure CPU threads (1–16). Not a hard operating-system resource cap. |
| `--preview` | Off | Analyze and save cue evidence only; do not export music. |
| `-v`, `--verbose` | Off | Show detailed engine logs, cue timestamps and export paths. |
| `-q`, `--quiet` | Off | Hide per-track progress; show the final summary and errors. |

Source and output directories must not overlap unless in-place mode is explicitly selected. The cache must be outside music and output folders. Press Ctrl+C to stop; rerun the same command to skip completed exports. To regenerate existing outputs with a new version, choose a fresh output folder.

### Cue profiles

Choose a profile to compare different interpretations of the same cached predictions.

| Option | Behavior |
| --- | --- |
| `--profile autoq` | Default: fixed eight-pad DJ layout with the existing refinement logic. |
| `--profile native` | Cached Cue Fighter candidate labels, timestamps and colors; no additional snapping or relabeling. |
| `--profile structure` | All-In-One section starts and original section labels, with wrapper-assigned colors. |
| `--profile hybrid` | Combine native candidates with additional structure boundaries; prefer native labels within 150 ms. |
| `--max-profile-cues N` | Alternative profiles only: export up to N candidates (1–16, default 8). |

```bash
autoq "$HOME/Music/MyPlaylist" --profile native --limit 5
autoq "$HOME/Music/MyPlaylist" --profile structure --limit 5
autoq "$HOME/Music/MyPlaylist" --profile hybrid --max-profile-cues 16 --limit 5
```

Alternative profiles use the same cached detector settings as AutoQ (sensitivity 0.5, snap off, maximum 64 detector candidates), not Cue Fighter's standalone defaults. They still run all required engines when caches are missing. They do not force downbeat alignment. Candidate reports retain the full valid list even if the export is limited; profile-specific JSON files are stored alongside the existing analysis. Alternative selection modes: `--selection balanced` (default) favors whole-track coverage, `--selection musical` adds heuristic label and structural agreement weights, and `--selection chronological` preserves first-N diagnostics. These modes only select actual candidates; they do not guarantee musical correctness. The AutoQ fixed layout is unchanged. More than eight cues may require another pad bank or may not be imported by every DJ application or writer version. Use separate output directories to compare profiles; automatic output names include the alternative profile and selection names, and existing copies are skipped. No changes to original music or VirtualDJ database.

AppleDouble files (names starting with `._`) are excluded from MP3 scanning. Ctrl+C exits with status 130 and retains completed exports and saved caches. Completed batches with failures save `last-failures.json` in the cache.

### Terminal output

Default mode is designed for everyday use. Example (illustrative):

```text
VDJAutoQ 0.9.0a5 | 2 MP3 files | 4 CPU threads
[1/2] Analyzing: Track A.mp3
[1/2] Done: 6 cues | Audio verified | 24.1s
[2/2] Analyzing: Track B.mp3
[2/2] Done: 7 cues | Audio verified | 31.5s
2 successful, 0 skipped, 0 failed | 55.6s
Output: /home/user/Music/MyPlaylist - AutoCued
```

| Mode | Example | Best for |
| --- | --- | --- |
| Default | `autoq ~/Music/MyPlaylist` | Everyday preparation |
| Verbose | `autoq ~/Music/MyPlaylist -v` | Debugging analysis and cue placement |
| Quiet | `autoq ~/Music/MyPlaylist -q` | Large unattended batches |

Verbose and quiet are mutually exclusive. Errors remain visible. In default and quiet modes, child engine logs and Python inference output are written to the cache; some native library messages may still appear. Verbose mode shows engine output directly instead of fully saving it to the log.

### Maintenance commands

Run these separately from music processing.

| Option | What it does |
| --- | --- |
| `-h`, `--help` | Show available commands and options. |
| `--version` | Show the installed version. |
| `--doctor` | Check local dependencies. |
| `--check-update` | Check GitHub for a newer release. |
| `--update` | Install a newer VDJAutoQ release. |
| `--pre` | Include alpha, beta and release candidates with update/check-update. |

### Advanced options

Most users can leave these unchanged. Command-line options override environment variables.

| Option | Environment variable | Default path |
| --- | --- | --- |
| `--cache-dir PATH` | `AUTOQ_CACHE_DIR` | `~/AutoCue-V9-Cache` |
| `--cue-fighter-dir PATH` | `AUTOQ_CUE_FIGHTER_DIR` | `~/cue-fighter` |
| `--structure-cli PATH` | `AUTOQ_STRUCTURE_CLI` | `~/AutoCue-Structure/.venv/bin/all-in-one-infer` |

The cache stores model predictions, downbeats, per-bar bass measurements (`bass-v1.json`), cue evidence and per-track `engine.log` files under the source file SHA-256. Logs are replaced on each analysis attempt. Compatible older v6 analysis caches may also be reused. Use a separate cache when evaluating different model versions.

## Hot cue layout

| Pad | Color | Name | Intended position |
| ---: | --- | --- | --- |
| 1 | 🟢 Green | Mix In | Start of a usable mixing phrase |
| 2 | 🟡 Yellow | Build | First buildup |
| 3 | 🔴 Red | Drop 1 | First main drop |
| 4 | 🔵 Blue | Breakdown | Breakdown or break |
| 5 | 🟠 Orange | Build 2 | Second buildup |
| 6 | 🔴 Red | Drop 2 | Second main drop |
| 7 | 🟣 Purple | Mix Out | Outro or exit phrase |
| 8 | ⚪ Gray | End | Last detected downbeat, not necessarily physical end |

Not every track has all eight sections. Empty pads are intentional when the selector cannot find a suitable candidate.

## Audio quality and safety

VDJAutoQ does not re-encode MP3s. A 320 kbps source is not converted to a lower bitrate (and a lower-bitrate source is not upscaled).

The writer changes Serato cue entries on a temporary copy. FFmpeg compares decoded audio hashes before and after writing. If they differ, the export is rejected. Default copy mode leaves original music untouched. In-place mode replaces the original only after checks and a verified backup. VirtualDJ database XML is never modified.

Other metadata preservation depends on the upstream writer, and competing cue tags may remain. Export requires a filesystem that supports hard links for atomic, no-overwrite publication. Allow roughly the original library size in additional disk space, plus analysis caches and models.

## Updating

Install GitHub CLI (`gh`) and authenticate with `gh auth login` if needed.

```bash
autoq --check-update
autoq --update
```

Stable installations normally receive stable versions only. Alpha, beta and RC installations automatically include pre-releases. Stable users can opt in:

```bash
autoq --update --pre
```

The updater downloads a published wheel for VDJAutoQ into the existing virtual environment using uv. It does not downgrade, reinstall AI engines or modify music. It uses GitHub Releases from this repository; forks should configure their own trusted upstream in `src/vdjautoq/update.py`. Private repositories require authenticated access. There are no background update checks.

For installations older than the updater, reinstall once from the updated repository:

```bash
uv pip install --python "$HOME/VirtualDJ-AutoCue/.venv/bin/python" .
```

## How it works

| Component | Role |
| --- | --- |
| [Cue Fighter / CUE-DETR](https://github.com/monomadic/cue-fighter) | Pretrained cue position detection; Cue Fighter assigns heuristic labels. |
| [All-In-One-Infer](https://github.com/openmirlab/all-in-one-infer) | Musical structure and section boundaries. |
| [Beat This!](https://github.com/CPJKU/beat_this) | Beat and downbeat detection. |
| VDJAutoQ | Combines predictions, assigns pad names and exports verified copies. |

The final selector uses programmed rules rather than a separately trained classifier. Alpha.5 adds structure-aware refinement: it can move a weak drop candidate to a nearby model-supported chorus boundary, use a corroborated bridge or break to distinguish two drop cycles, and rank competing drop candidates using per-bar bass measurements. A buildup inferred from a lower-energy entry is marked as inferred in the cached `evidence.json`. It retains the previous selector when supporting measurements are unavailable or weak. No new AI engine or user training is required. These refinements are experimental; agreement between models does not guarantee musical correctness. The pretrained models do not learn from user corrections.

## Troubleshooting

| Problem | What to try |
| --- | --- |
| `autoq: command not found` | Add `~/.local/bin` to PATH. |
| Missing dependency | Run `autoq --doctor` and check installation instructions. |
| No new output files | Existing copies are skipped. Use a new output folder; check that your source contains MP3s. |
| Incorrect or old hot cues | Import a fresh output path in VirtualDJ; verify the cue predictions. |
| Analysis failed | Rerun with `--verbose` or inspect the log path printed with the error. |
| No update found | Check your installed version, release channel, and GitHub access. |

Diagnostic logs and JSON may contain local file paths. Review them before sharing publicly.

## Contributing

Contributions, bug reports and forks are welcome. Please include the VDJAutoQ version and relevant, redacted diagnostic output when reporting a bug. Do not upload copyrighted music, private databases, credentials, caches or model weights.

Run offline tests from the repository root:

```bash
PYTHONPATH=src python -m unittest discover -s tests -v
```

Development uses feature/fix branches and pull requests into protected `main`. Tests must pass before merging. A release-ready PR includes a new PEP 440 package version in `pyproject.toml` and an entry in [CHANGELOG.md](CHANGELOG.md). GitHub Actions builds packages, tags and publishes new versions; ordinary merges without a version change do not create a new release. Alpha, beta and RC versions publish as pre-releases. See [MAINTAINERS.md](MAINTAINERS.md) for setup, release policy and retries. CI tests the wrapper, not real audio inference or VirtualDJ import.

## License

VDJAutoQ wrapper code is provided under the [MIT license](LICENSE). Third-party tools and model weights have separate terms and are not bundled in this repository. Read [THIRD_PARTY.md](THIRD_PARTY.md) before using or redistributing them.

**Current limitations:** MP3 only; Linux-focused; cue classification remains experimental. No claim of guaranteed cue accuracy or full cross-platform compatibility.


## Alpha.7 experimental options

| Option | Behavior |
| --- | --- |
| `--in-place` | Stage and verify a replacement, retaining a mandatory adjacent `.mp3.autoq.bak` backup. Close DJ software first. Existing backups block reprocessing. |
| `--backup` | Explicit acknowledgement of mandatory in-place backup; not needed for copies. |
| `--overwrite-cues` | Permit replacing existing Serato marker data. Otherwise tagged tracks are skipped. |
| `--force` | Replace existing separate exports; requires overwrite permission. Does not bypass in-place backup protection. |
| `--repair-tags` | Normalize recoverable Markers2 envelopes on staged copies, before writing or after a failed writer readback; requires overwrite permission. Recognized Serato trailing-A variants are supported only with complete, unambiguous record framing. Unrecoverable tags are rejected, not discarded. |
| `--fast` | Baseline cue selection without additional bass refinement; still runs required pretrained engines. |
| `--accurate` | Default experimental musical refinement, including relative phrase and bass repetition evidence. |
| `--device cpu / auto / cuda` | Beat This device. CPU is default; auto detects CUDA/ROCm availability. External engines use independent device settings. |
| `--batch-size N` | Optional multi-track CUE-DETR and All-In-One CLI batches (1–16, default 1). Preview/new copies only; individual fallback. |
| `--install-ui` | Install lightweight UI and metadata dependencies in the existing venv. Required once after upgrading from alpha.6 if missing. |

Try separate copies first. In-place example (only use on expendable test files initially):

```bash
autoq "$HOME/Music/Test Copies" --in-place --backup
```

Backups are not automatically deleted. To restore, close your DJ software and copy the verified backup over the corresponding MP3 after retaining any newer version you want. VirtualDJ may retain previously imported cues in its own database; AutoQ does not change that database.

Before publication, the wrapper checks the Markers2 payload, uses Cue Fighter readback to compare slot numbers, exact milliseconds, labels and requested colors, compares the exact ordered non-CUE Markers2 records, and verifies identical decoded audio. This does not prove VirtualDJ import or preservation of every other ID3 tag. Alpha.8 compatibility fixes were exercised on one CachyOS library: 58/58 cumulative successful exports across three runs, including recovery of 26 previously failed tracks. This is not a guarantee for other libraries or musical cue accuracy. Relative phrase and repetition evidence are heuristic, not a new trained model. Batched CLI inference amortizes startup when upstream supports it; no daemon is used. Actual GPU inference, cold/cached speedups and cross-distro live installation are not yet validated. Test copies first. Existing database-only cues are not visible to the wrapper.

### Installer options

Run `bash install.sh --help` for the complete list. `--check-only` checks prerequisites without installation or model-license acceptance. `--install-system-deps` offers a distribution-specific package command and requires confirmation; `--skip-system-deps` leaves privileged changes disabled (default). `--install-dir PATH` selects custom engine locations and prints environment exports required for later runs. `--verbose` enables shell tracing. Fedora/openSUSE FFmpeg availability depends on configured repositories. Arch/CachyOS, Debian-family, Fedora-family and openSUSE detection is covered by offline fixtures; full live installation on each family is not verified.

### Performance and validation

For a cold versus cached comparison, run the same preview command twice with a fresh dedicated cache and the same profile, device and batch size. Compare elapsed times and per-engine logs. Batch prefetch logs are stored in the cache root; the live Rich progress bar covers the subsequent per-track processing, not precise progress inside external inference. A different device may reuse existing predictions; use a fresh cache to compare device-specific inference.

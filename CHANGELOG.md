# Changelog

## Unreleased (alpha.9)

- Recommended copy processing regenerates embedded cues and attempts lossless source-tag recovery without overwriting existing exports or originals.
- Automatically normalize newly generated unreadable marker envelopes before requiring semantic readback, non-cue record preservation and audio verification.
- Add cached multi-band and arrangement features (spectral shape, pitch-class proxy, rhythmic spectral flux) for experimental accurate-mode refinement. Use track-relative energy contrast, corroborated chorus arrivals and distinct cycle evidence; retain high-contrast results when applying continuous-energy rules.
- Record arrangement candidates, repeated chorus similarity and heuristic confidence for changes. No new pretrained model or genre classifier; real-world musical accuracy is not yet established.
- Add whole-track rhythmic transition evidence using 16 relative bar subdivisions, low/high onset patterns, arrangement novelty and relative phrase support. Permit independently corroborated native or chorus arrivals without requiring both model labels; retain distinct-cycle and chronological safeguards.
- Cache rhythm measurements separately in rhythm-v1.json; preserve existing model caches and fast mode.
- Add synthetic regressions for continuous grooves, local buildup correction, repeated choruses, high-contrast preservation, syncopated groove transitions and safe fallback.

## 0.9.0-alpha.8

- Simplify interactive setup with recommended defaults and optional advanced settings.
- Improve menu rendering, selectable navigation, cursor focus, editable music folder prefixes and final Run selection.
- Accept recognized Serato trailing-A Markers2 envelope variants only when complete marker framing is unambiguous; retain non-cue byte comparison, cue readback and audio verification.
- Retry authorized lossless envelope normalization after failed Cue Fighter readback; require successful exact cue verification before publication.
- Include writer stderr in readback errors and add wizard and metadata compatibility regression tests.
- Tested on one CachyOS music library: recovered 26 previously failed tracks, reaching 58/58 cumulative exports across three runs. Musical placement and wider library compatibility remain experimental.

## 0.9.0-alpha.7

- Add experimental whole-song transition classification, meter estimates, relative phrase support and bass-pattern repetition evidence.
- Add staged in-place replacement, mandatory backups, explicit overwrite and lossless envelope repair options, marker payload presence and decoded audio checks. Reject unrecoverable tags rather than deleting marker data.
- Add baseline fast mode, CPU/auto selection, engine timings, ETA and distro prerequisite guidance.
- Verify staged embedded cue slots, milliseconds, labels and colors via Cue Fighter readback; protect original hashes, backups and cache identity.
- Add opt-in multi-track CUE-DETR and All-In-One CLI processing, Beat This CPU/auto/CUDA selection, and individual fallback.
- Add live Rich per-track progress, reversible wizard steps, dependency bootstrap, installer check-only/custom-path options and explicit privileged consent.
- Add regression coverage for musical-cycle preservation, cue readback, batch collisions, backup safety, wizard navigation and distro detection. Real music, hardware acceleration, speedups and live distro installs remain unvalidated.

- Recolor the existing ASCII banner and terminal menus with the white, black and red brand palette.
- Add optional Prompt Toolkit menus, inline path placeholders, directory completion and Rich configuration and batch summaries.
- Add `--install-ui` for lightweight dependencies and retain a dependency-free fallback for alpha.6 upgrades.
- Shorten engine failure messages outside verbose mode; retain detailed failure reports.

## 0.9.0-alpha.6

- Add a gradient VDJAutoQ banner, arrow-key selection menus, descriptive options and example directory paths; remove the Interactive setup heading.
- Support environment variables and optional outer quotes in folder prompts; explain that spaces need no quotes.
- Retain numbered fallback for basic terminals and NO_COLOR.

- Add interactive numbered terminal wizard and direct `--interactive` flag.
- Add balanced and experimental musical whole-song candidate ranking alongside chronological diagnostics.
- Skip AppleDouble files, handle Ctrl+C without Python traceback, and save failed-track reports.

- Add optional native, structure and hybrid cue profiles alongside the unchanged default AutoQ layout.
- Add configurable 1–16 cue export limit for alternative profiles and retain full candidate evidence.
- Use separate default output paths and profile-specific cache reports for comparisons.
- Add profile regression tests and document detector settings and export limitations.

## 0.9.0-alpha.5

- Refine weak drop candidates using model-supported musical structure and sustained bass evidence measured per bar.
- Use corroborated breaks or bridges to separate drop cycles and avoid choosing repeated chorus entries prematurely.
- Identify possible buildup entries from weaker model-backed transitions; distinguish inferred labels in the evidence JSON.
- Cache supporting bass measurements and retain the baseline when those measurements are unavailable or weak.
- Add four synthetic regression tests and update README documentation.
- No new AI engine or training requirement; audio export, CLI options and updater are unchanged. Cue classification remains experimental.

## 0.9.0-alpha.4

- Simplify default analysis progress and display cue counts, audio verification and elapsed time.
- Add mutually exclusive verbose and quiet analysis modes.
- Capture engine diagnostics in the analysis cache in non-verbose modes.
- Document CLI parameters and add output-mode tests.
- No change to cue selection or audio export.

## 0.9.0-alpha.3

- Fix executable path validation during batch processing.

## 0.9.0-alpha.2

- Add `autoq --check-update` and `autoq --update` using GitHub release wheels.
- Add opt-in pre-release updates for stable users; preserve existing AI environments.
- Automate tested releases on version changes merged to main, including release candidates.
- Read the installed package version instead of maintaining a separate CLI version string.
- No change to cue-selection logic.

## 0.9.0-alpha.1

- Initial experimental command-line wrapper and three-model integration.

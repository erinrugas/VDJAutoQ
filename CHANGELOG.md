# Changelog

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

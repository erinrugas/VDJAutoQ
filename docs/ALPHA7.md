# Alpha.7 integration checklist

This is a work-in-progress release checklist, not a claim of completed features.
All remaining work is tracked in this single pull request and roadmap issue #4.

## Musical intelligence
- [ ] Evaluate complete-track candidates with structural, beat, meter, phrase and repetition evidence.
- [ ] Distinguish build, drop, breakdown and exit cues without forcing missing sections or hardcoding song positions.
- [ ] Preserve fixed eight-pad layout and alternative profiles.
- [ ] Test synthetic regressions and evaluate known and unseen tracks separately.

## In-place processing and safety
- [ ] Implement --in-place, --backup, --force, --overwrite-cues and --repair-tags.
- [ ] Protect existing cues, use atomic verified replacement, and retain originals on errors.
- [ ] Verify cue metadata and decoded audio; preserve recoverable metadata.
- [ ] No VirtualDJ XML writes. Preview must never modify music.

## Performance
- [ ] Measure cold/cache and per-engine timings.
- [ ] Improve resource control and cache reuse; investigate persistent models within one invocation.
- [ ] Implement validated fast/accurate modes and supported device selection with CPU fallback.
- [ ] Clean cancellation, progress/ETA and meaningful failure reports.

## Linux installer
- [ ] Detect Arch, Debian/Ubuntu, Fedora and openSUSE families; check dependencies first.
- [ ] Ask before privileged changes; isolate Python environments.
- [ ] Test distro detection and installation paths; document tested versus untested configurations.

## Release gate
- [ ] Complete outstanding TUI integration, expose new options and verify upgrade from alpha.6.
- [ ] Update README, CLI help, CHANGELOG and compatibility documentation.
- [ ] Pass CI, request @codex review, fix substantive findings and resolve review threads.
- [ ] Verify real music export on copies before recommending in-place mode.
- [ ] Bump to 0.9.0a7 only when ready, merge protected main, and verify release/update.

Keep the PR in draft until implementation is ready for review. Do not treat this checklist commit as implementation.

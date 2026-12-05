# Alpha.7 integration checklist

Implementation is consolidated in PR #9 and roadmap issue #4. Implementation and validation are tracked separately.

## Implemented in the branch
- [x] Experimental whole-song transition classification, meter, relative phrase and bass-pattern evidence; preserve established cue cycles and fixed pad layout.
- [x] In-place/copy processing flags, mandatory original backups, explicit overwrite consent, staged cue readback and decoded audio verification.
- [x] Source hash rechecks, no VirtualDJ XML writes, preview without music exports.
- [x] CPU thread controls, fast/accurate selection, Beat This device detection, opt-in multi-track external engine batching and per-track fallback.
- [x] Rich progress, ETA, reversible wizard fields, dependency bootstrap, installer check-only/custom paths and privileged consent.
- [x] Distro detection fixtures, synthetic musical regression and file safety tests.
- [x] README and CHANGELOG synchronized.

## Remaining validation and limitations
- [ ] Final CI and Codex review for release head.
- [ ] Known/unseen real tracks: cue quality, VirtualDJ import, decoded audio and non-cue metadata preservation.
- [ ] Real cold/cached timings, upstream batch behavior, GPU compatibility.
- [ ] Full live installs on supported distro families, and alpha.6 upgrade test.
- [x] Conservative reversible Markers2 envelope normalization; preserve decoded marker bytes, reject ambiguous corruption, require upstream readback. Real malformed-library fixtures remain unverified.
- [ ] Final version bump, protected main merge, release publication and update verification.

Do not interpret offline tests as real audio or hardware validation. Default to separate copies; do not recommend in-place operation until verified on expendable copies.

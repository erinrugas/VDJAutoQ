# Third-party software and models

VDJAutoQ is independent of VirtualDJ and is not endorsed by its developers.
The MIT license covers only VDJAutoQ's own wrapper code and documentation.
No third-party source code, model weights or music are bundled in this repository.

- [Cue Fighter](https://github.com/monomadic/cue-fighter): external detector and metadata writer. No explicit license was visible in the upstream repository when checked; public availability does not grant redistribution rights. Do not vendor, redistribute or modify its code for publication without permission or a suitable license. Installer fetches the original repository for local use; confirm applicable permissions before using or distributing it. CUE-DETR predicts positions, Cue Fighter assigns heuristic labels.
- [CUE-DETR weights](https://huggingface.co/disco-eth/cue-detr): model card lists MIT; see upstream for citations and terms.
- [Beat This!](https://github.com/CPJKU/beat_this): MIT code and published weights.
- [All-In-One-Infer](https://github.com/openmirlab/all-in-one-infer): MIT package code; original structure checkpoints CC BY-NC-SA 4.0. Credit Taejun Kim and Juhan Nam (WASPAA 2023). Noncommercial use only for those weights; consult authors before commercial DJ use. See upstream manifest and notices, including Demucs and madmom-infer dependencies and their separate terms.
- [FFmpeg](https://ffmpeg.org/legal.html), PyTorch, uv, Rust and transitive dependencies retain their own terms.

The installer requires acknowledgment of noncommercial model terms. No claim is made that the entire dependency stack is OSI-approved or suitable for commercial use. Model files download from upstream on first use. Upstream revisions are not fully pinned in this alpha.

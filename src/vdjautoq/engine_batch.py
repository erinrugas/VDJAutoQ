"""Use the upstream detector's multi-track CLI to amortize model loading."""
from pathlib import Path

def distinct_stem_batches(paths, size=4):
    if size<1: raise ValueError('Batch size must be positive')
    batch=[]; stems=set()
    for path in paths:
        path=Path(path)
        if batch and (len(batch)>=size or path.stem in stems):
            yield batch
            batch=[]; stems=set()
        batch.append(path); stems.add(path.stem)
    if batch: yield batch

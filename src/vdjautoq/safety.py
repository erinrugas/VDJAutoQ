"""Conservative MP3 tag handling and publication. No audio re-encoding."""
import os
import shutil
from pathlib import Path

def marker_frames(path):
    from mutagen.id3 import ID3, ID3NoHeaderError
    try: tags=ID3(path)
    except ID3NoHeaderError: return []
    return [frame for frame in tags.getall('GEOB') if frame.desc.lower().startswith('serato markers')]

def repair_markers(path):
    """Explicitly remove only Serato marker GEOB frames on a staged copy."""
    from mutagen.id3 import ID3
    tags=ID3(path)
    keys=[frame.HashKey for frame in marker_frames(path)]
    if not keys: raise ValueError('No Serato marker frames to repair')
    for key in keys: del tags[key]
    tags.save(path,v2_version=3)

def publish(tmp,dest,source,sha,digest,*,in_place=False,force=False,backup=False):
    if source.is_symlink(): raise ValueError('Refusing symlink source')
    if digest(source)!=sha: raise ValueError('Source changed during processing')
    if dest.is_symlink(): raise ValueError('Refusing symlink destination')
    if in_place:
        if source.stat().st_nlink!=1: raise ValueError('Refusing hardlinked source')
        # In-place always retains a byte-for-byte backup, never overwrites it.
        bak=source.with_name(source.name+'.autoq.bak')
        if bak.exists() or bak.is_symlink():
            raise ValueError('Backup already exists; move it to a safe location before reprocessing')
        try:
            with bak.open('xb') as stream, source.open('rb') as original:
                shutil.copyfileobj(original,stream)
                stream.flush(); os.fsync(stream.fileno())
            shutil.copystat(source,bak)
            if digest(bak)!=sha or digest(source)!=sha:
                raise ValueError('Backup or source verification failed')
        except Exception:
            # Keep any backup for inspection; never replace the original on error.
            raise
    with tmp.open('rb') as stream: os.fsync(stream.fileno())
    if in_place or force:
        os.replace(tmp,dest)
    else:
        os.link(tmp,dest)

def verify_markers(path, cues):
    """Verify presence of a nonempty Serato marker payload.
    This is a structural check, not a semantic decoder or a DJ import test.
    """
    frames=[f for f in marker_frames(path) if f.desc.lower()=='serato markers2']
    if not cues or len(frames)!=1 or not frames[0].data:
        raise ValueError('Missing or ambiguous Serato Markers2 payload')
    return True

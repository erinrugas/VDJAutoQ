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
    if source.is_symlink() or dest.is_symlink() or digest(source)!=sha:
        raise ValueError('Source or destination changed before publication')
    if in_place and source.stat().st_nlink!=1:
        raise ValueError('Source became hardlinked before publication')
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

def verify_cues(writer, path, expected):
    """Read back exact slot, millisecond, label and RGB values via Cue Fighter."""
    import json
    import subprocess
    def canonical(cues):
        result={}
        for cue in cues:
            index=cue['index']
            if type(index) is not int or not 0<=index<=15 or index in result:
                raise ValueError('Invalid or duplicate cue slot')
            ms=cue['ms']
            if type(ms) is not int or ms<0:
                raise ValueError('Invalid cue timestamp')
            color=cue.get('color')
            label=cue.get('label') or ''
            result[index]=(ms,label,color.lstrip('#').upper() if color else None)
        return result
    actual=canonical(json.loads(subprocess.check_output([str(writer),'read',str(path)],text=True))['cues'])
    wanted=canonical(expected)
    if not wanted or actual.keys()!=wanted.keys():
        raise ValueError('Embedded cue slots differ from requested slots')
    for index,(ms,label,color) in wanted.items():
        a_ms,a_label,a_color=actual[index]
        if (ms,label)!=(a_ms,a_label) or (color is not None and color!=a_color):
            raise ValueError(f'Embedded cue {index+1} differs from requested timestamp, label or color')
    return True

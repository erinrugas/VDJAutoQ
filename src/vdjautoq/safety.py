"""Conservative MP3 tag handling and publication. No audio re-encoding."""
import os
import shutil
from pathlib import Path

def marker_frames(path):
    from mutagen.id3 import ID3, ID3NoHeaderError
    try: tags=ID3(path)
    except ID3NoHeaderError: return []
    return [frame for frame in tags.getall('GEOB') if frame.desc.lower().startswith('serato markers')]

def decode_marker_payload(raw):
    """Decode standard and Serato's documented trailing-A envelope variants.

    Accept an alternative only when complete record framing succeeds and all
    viable interpretations contain exactly the same records. Never guess
    missing nonzero payload bytes or strip arbitrary invalid characters.
    """
    import base64
    import binascii
    if not raw.startswith(b'\x01\x01'):
        raise ValueError('Unknown Markers2 envelope version')
    encoded,sep,tail=raw[2:].partition(b'\0')
    if sep and any(tail):
        raise ValueError('Unexpected data after Markers2 terminator')
    encoded=b''.join(encoded.split())
    unpadded=encoded.rstrip(b'=')
    padding=len(encoded)-len(unpadded)
    if not unpadded or b'=' in unpadded or padding>2:
        raise ValueError('Invalid Markers2 base64; refusing lossy recovery')
    # triseratops' envelope encoder appends A when canonical length % 4
    # is 0 or 3. Its MP3 decoder can also append A to a %4==1 chunk.
    # Only remove this documented sentinel, not an arbitrary last symbol.
    candidates=[unpadded]
    if not padding and unpadded.endswith(b'A') and len(unpadded)%4 in (0,1):
        candidates.append(unpadded[:-1])
    valid=[]
    for value in candidates:
        if not value or len(value)%4==1:
            continue
        try:
            inner=base64.b64decode(value+b'='*((-len(value))%4),validate=True)
            if base64.b64encode(inner).rstrip(b'=')!=value:
                continue
            records=inner_marker_records(inner)
        except (ValueError,binascii.Error):
            continue
        valid.append((inner,records))
    if not valid:
        raise ValueError('Invalid Markers2 base64 or record framing; refusing lossy recovery')
    if any(records!=valid[0][1] for _,records in valid[1:]):
        raise ValueError('Ambiguous Markers2 envelope; refusing lossy recovery')
    # Prefer the full standard decoding if it is valid. A trailing zero byte
    # outside all records is padding, not a change to marker contents.
    return valid[0][0],tail

def inner_marker_records(inner):
    """Consume every length-framed record; only zero padding may follow."""
    if not inner.startswith(b'\x01\x01'):
        raise ValueError('Unknown inner marker version')
    records=[]
    pos=2
    while pos<len(inner):
        if inner[pos]==0:
            if any(inner[pos:]):
                raise ValueError('Nonzero data after inner marker padding')
            break
        end=inner.find(b'\0',pos)
        if end<0 or end+5>len(inner):
            raise ValueError('Truncated inner marker header')
        name=inner[pos:end]
        if not all(32<=byte<=126 for byte in name):
            raise ValueError('Invalid inner marker name')
        size=int.from_bytes(inner[end+1:end+5],'big')
        stop=end+5+size
        if stop>len(inner):
            raise ValueError('Truncated inner marker record')
        records.append((name,inner[end+5:stop]))
        pos=stop
    return records

def normalize_marker_payload(raw):
    import base64
    inner,tail=decode_marker_payload(raw)
    inner_marker_records(inner)
    canonical=base64.b64encode(inner).rstrip(b'=')
    # Use canonical unpadded chunks with an explicit outer terminator.
    return b'\x01\x01'+b'\n'.join(canonical[i:i+72] for i in range(0,len(canonical),72))+b'\0'+tail

def noncue_markers(path):
    """Compare exact non-CUE record payloads, in order, before/after writing."""
    frames=[f for f in marker_frames(path) if f.desc.lower()=='serato markers2']
    if not frames: return []
    if len(frames)!=1: raise ValueError('Ambiguous Markers2 frames')
    inner,_=decode_marker_payload(frames[0].data)
    return [(name,data) for name,data in inner_marker_records(inner) if name!=b'CUE']

def verify_noncue_markers(path, expected):
    if noncue_markers(path)!=expected:
        raise ValueError('Non-cue marker data changed during staged write')

def repair_markers(path, writer):
    """Leave readable tags alone; repair only a reversible envelope on a staged copy."""
    import subprocess
    from mutagen.id3 import ID3
    frames=[f for f in marker_frames(path) if f.desc.lower()=='serato markers2']
    if not frames: return False
    if len(frames)!=1: raise ValueError('Ambiguous Markers2 frames')
    # A successful upstream read alone does not prove complete consumption.
    noncue_markers(path)
    command=[str(writer),'read',str(path)]
    try:
        subprocess.check_output(command,text=True,stderr=subprocess.PIPE)
        return False
    except subprocess.CalledProcessError:
        pass
    tags=ID3(path,translate=False)
    frame=tags[frames[0].HashKey]
    original_inner,_=decode_marker_payload(frame.data)
    original_records=inner_marker_records(original_inner)
    repaired=normalize_marker_payload(frame.data)
    if repaired==frame.data: raise ValueError('Marker corruption is not recoverable by envelope normalization')
    frame.data=repaired
    if tags.version[1] not in (3,4):
        raise ValueError('Unsupported ID3 version for safe repair')
    tags.save(path,v2_version=tags.version[1])
    updated=[f for f in marker_frames(path) if f.desc.lower()=='serato markers2']
    if len(updated)!=1 or inner_marker_records(decode_marker_payload(updated[0].data)[0])!=original_records:
        raise ValueError('Marker records changed during envelope repair')
    subprocess.check_output(command,text=True,stderr=subprocess.PIPE)
    return True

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

def verify_cues(writer, path, expected, *, repair=False):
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
    command=[str(writer),'read',str(path)]
    try:
        output=subprocess.check_output(command,text=True,stderr=subprocess.PIPE)
    except subprocess.CalledProcessError as exc:
        if not repair:
            raise ValueError('Cue Fighter readback failed: '+(exc.stderr or str(exc)).strip()) from exc
        # Cue Fighter may emit a noncanonical envelope that its own reader
        # rejects. Repair the staged output, then require real readback.
        try:
            repair_markers(path,writer)
            output=subprocess.check_output(command,text=True,stderr=subprocess.PIPE)
        except subprocess.CalledProcessError as retry:
            raise ValueError('Cue Fighter readback after envelope repair failed: '+(retry.stderr or str(retry)).strip()) from retry
        except ValueError as retry:
            raise ValueError('Cue Fighter readback failed: '+(exc.stderr or str(exc)).strip()+'; envelope repair: '+str(retry)) from retry
    actual=canonical(json.loads(output)['cues'])
    wanted=canonical(expected)
    if not wanted or actual.keys()!=wanted.keys():
        raise ValueError('Embedded cue slots differ from requested slots')
    for index,(ms,label,color) in wanted.items():
        a_ms,a_label,a_color=actual[index]
        if (ms,label)!=(a_ms,a_label) or (color is not None and color!=a_color):
            raise ValueError(f'Embedded cue {index+1} differs from requested timestamp, label or color')
    return True

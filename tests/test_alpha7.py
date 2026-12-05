import hashlib
import tempfile
import unittest
from pathlib import Path
from vdjautoq.musical import meter_from_beats, classify, phrase_evidence, repetition_similarity
from vdjautoq.safety import publish

def digest(p): return hashlib.sha256(p.read_bytes()).hexdigest()

class Alpha7Tests(unittest.TestCase):
    def test_meter(self):
        self.assertEqual(meter_from_beats([i*.5 for i in range(40)],list(range(0,20,2))),4)
        self.assertEqual(meter_from_beats([i*.5 for i in range(30)],[i*1.5 for i in range(10)]),3)
        self.assertIsNone(meter_from_beats([],list(range(10))))

    def test_structural_drop_without_native_drop(self):
        grid=list(range(0,50,2))
        bass=[.2]*4+[1.0]*8+[.2]*4+[1.0]*8
        structure={'segments':[{'start':8,'label':'verse'},{'start':24,'label':'bridge'},{'start':32,'label':'verse'}]}
        baseline=[{'index':0,'ms':0},{'index':7,'ms':48000}]
        cues,evidence=classify([],structure,grid,50,bass,baseline,{})
        self.assertEqual({c['index']:c['ms'] for c in cues},{0:0,2:8000,3:24000,5:32000,7:48000})
        self.assertTrue(evidence['_musical']['experimental'])

    def test_atomic_in_place_backup(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'song.mp3'; source.write_bytes(b'original')
            tmp=Path(td)/'staged'; tmp.write_bytes(b'updated')
            publish(tmp,source,source,digest(source),digest,in_place=True)
            self.assertEqual(source.read_bytes(),b'updated')
            self.assertEqual(source.with_name('song.mp3.autoq.bak').read_bytes(),b'original')

    def test_existing_backup_blocks_replacement(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'song.mp3'; source.write_bytes(b'original')
            source.with_name('song.mp3.autoq.bak').write_bytes(b'backup')
            tmp=Path(td)/'staged'; tmp.write_bytes(b'updated')
            with self.assertRaises(ValueError):
                publish(tmp,source,source,digest(source),digest,in_place=True)
            self.assertEqual(source.read_bytes(),b'original')

    def test_source_change_blocks_publication(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'song.mp3'; source.write_bytes(b'original')
            tmp=Path(td)/'staged'; tmp.write_bytes(b'updated')
            sha=digest(source); source.write_bytes(b'changed')
            with self.assertRaises(ValueError):
                publish(tmp,source,source,sha,digest,in_place=True)
            self.assertEqual(source.read_bytes(),b'changed')

    def test_relative_phrase_support(self):
        self.assertEqual(phrase_evidence({0:[],8:[],16:[]},0,8)['8'],2)
        self.assertEqual(repetition_similarity([1,2,1,2,1,2,1,2],0,4),1)

    def test_marker_presence_check(self):
        from types import SimpleNamespace
        from unittest.mock import patch
        from vdjautoq.safety import verify_markers
        with patch('vdjautoq.safety.marker_frames',return_value=[]):
            with self.assertRaises(ValueError): verify_markers('unused',[{}])
        with patch('vdjautoq.safety.marker_frames',return_value=[SimpleNamespace(desc='Serato Markers2',data=b'payload')]):
            self.assertTrue(verify_markers('unused',[{}]))

    def test_semantic_readback(self):
        import json
        from unittest.mock import patch
        from vdjautoq.safety import verify_cues
        expected=[dict(index=2,ms=16000,label='Drop 1',color='FF0000')]
        with patch('subprocess.check_output',return_value=json.dumps({'cues':expected})):
            self.assertTrue(verify_cues('writer','staged.mp3',expected))
        for changed in (dict(ms=16001),dict(label='Build'),dict(color='FFFFFF'),dict(index=3)):
            actual=[dict(expected[0],**changed)]
            with patch('subprocess.check_output',return_value=json.dumps({'cues':actual})):
                with self.assertRaises(ValueError): verify_cues('writer','staged.mp3',expected)
        with patch('subprocess.check_output',return_value=json.dumps({'cues':expected*2})):
            with self.assertRaises(ValueError): verify_cues('writer','staged.mp3',expected)

    def test_batch_stems_are_unique(self):
        from vdjautoq.engine_batch import distinct_stem_batches
        paths=[Path('a/song.mp3'),Path('b/song.mp3'),Path('b/other.mp3')]
        self.assertEqual(list(distinct_stem_batches(paths,2)),[paths[:1],paths[1:]])

    def test_final_source_recheck_blocks_publish(self):
        with tempfile.TemporaryDirectory() as td:
            source=Path(td)/'song.mp3'; source.write_bytes(b'original')
            tmp=Path(td)/'staged'; tmp.write_bytes(b'updated')
            dest=Path(td)/'output.mp3'
            sha=digest(source)
            from unittest.mock import Mock
            changed=Mock(side_effect=[sha,'different'])
            with self.assertRaises(ValueError):
                publish(tmp,dest,source,sha,changed)
            self.assertFalse(dest.exists())

    def test_repair_normalizes_envelope_without_changing_marker_bytes(self):
        import base64
        from vdjautoq.safety import normalize_marker_payload
        data=bytes(range(1,90))
        inner=b'\x01\x01'+b'LOOP\0'+len(data).to_bytes(4,'big')+data+b'\0'
        encoded=base64.b64encode(inner)
        raw=b'\x01\x01'+encoded
        repaired=normalize_marker_payload(raw)
        self.assertTrue(repaired.endswith(b'\0'))
        payload=b''.join(repaired[2:-1].split())
        self.assertEqual(base64.b64decode(payload+b'='*((-len(payload))%4)),inner)
        self.assertEqual(normalize_marker_payload(repaired),repaired)

    def test_repair_rejects_ambiguous_or_invalid_payload(self):
        from vdjautoq.safety import normalize_marker_payload
        for raw in (b'\x02\x01AAAA',b'\x01\x01A',b'\x01\x01AQE!\0',
                    b'\x01\x01AQE\0unexpected',b'\x01\x01AQ=E',
                    b'\x01\x01AQF\0',b'\x01\x01AAAA'):
            with self.subTest(raw=raw), self.assertRaises(ValueError):
                normalize_marker_payload(raw)

    def test_inner_marker_truncation_and_hidden_remainder(self):
        import base64
        from vdjautoq.safety import normalize_marker_payload
        for inner in (b'\x01\x01LOOP\0\x00\x00\x00\x10abc',
                      b'\x01\x01LOOP\0\x00\x00',
                      b'\x01\x01\0hidden',
                      b'\x01\x01COLOR'):
            with self.subTest(inner=inner), self.assertRaises(ValueError):
                normalize_marker_payload(b'\x01\x01'+base64.b64encode(inner))

    def test_noncue_records_must_survive_write(self):
        from unittest.mock import patch
        from vdjautoq.safety import verify_noncue_markers
        original=[(b'LOOP',b'loop payload'),(b'UNKNOWN',b'opaque')]
        for actual in ([],original[:1],[(b'LOOP',b'changed'),original[1]],original[::-1]):
            with patch('vdjautoq.safety.noncue_markers',return_value=actual):
                with self.assertRaises(ValueError):
                    verify_noncue_markers('staged.mp3',original)
        with patch('vdjautoq.safety.noncue_markers',return_value=original):
            verify_noncue_markers('staged.mp3',original)

    def test_serato_trailing_a_envelope_variants(self):
        import base64
        from vdjautoq.safety import decode_marker_payload, inner_marker_records, normalize_marker_payload
        for length in range(1,160):
            data=bytes((i%251)+1 for i in range(length))
            inner=b'\x01\x01UNKNOWN\0'+length.to_bytes(4,'big')+data
            encoded=base64.b64encode(inner).rstrip(b'=')
            if len(encoded)%4==2:
                continue
            wire=encoded+b'A'
            raw=b'\x01\x01'+b'\n'.join(wire[i:i+72] for i in range(0,len(wire),72))+b'\0'*10
            with self.subTest(length=length):
                recovered,_=decode_marker_payload(raw)
                self.assertEqual(inner_marker_records(recovered),[(b'UNKNOWN',data)])
                normalized=normalize_marker_payload(raw)
                self.assertEqual(inner_marker_records(decode_marker_payload(normalized)[0]),[(b'UNKNOWN',data)])

    def test_serato_sentinel_does_not_authorize_truncated_noncue_record(self):
        import base64
        from vdjautoq.safety import decode_marker_payload
        inner=b'\x01\x01LOOP\0'+(99).to_bytes(4,'big')+b'abc'
        encoded=base64.b64encode(inner).rstrip(b'=')
        with self.assertRaises(ValueError):
            decode_marker_payload(b'\x01\x01'+encoded+b'A\0')

    def test_serato_sentinel_preserves_real_terminal_zero_in_record(self):
        import base64
        from vdjautoq.safety import decode_marker_payload,inner_marker_records
        for length in range(1,20):
            data=b'\x00'*length
            inner=b'\x01\x01UNKNOWN\0'+length.to_bytes(4,'big')+data
            encoded=base64.b64encode(inner).rstrip(b'=')
            with self.subTest(length=length):
                decoded,_=decode_marker_payload(b'\x01\x01'+encoded+b'\0')
                self.assertEqual(inner_marker_records(decoded),[(b'UNKNOWN',data)])

    def test_post_write_readback_repairs_and_verifies(self):
        import json, subprocess
        from unittest.mock import patch
        from vdjautoq.safety import verify_cues
        expected=[dict(index=2,ms=16000,label='Drop 1',color='FF0000')]
        error=subprocess.CalledProcessError(1,['writer','read'],stderr='invalid envelope')
        with patch('subprocess.check_output',side_effect=[error,json.dumps({'cues':expected})]), patch('vdjautoq.safety.repair_markers',return_value=True) as repair:
            self.assertTrue(verify_cues('writer','staged.mp3',expected,repair=True))
            repair.assert_called_once_with('staged.mp3','writer')
        with patch('subprocess.check_output',side_effect=error), patch('vdjautoq.safety.repair_markers') as repair:
            with self.assertRaisesRegex(ValueError,'invalid envelope'):
                verify_cues('writer','staged.mp3',expected)
            repair.assert_not_called()
        with patch('subprocess.check_output',side_effect=error), patch('vdjautoq.safety.repair_markers',return_value=True):
            with self.assertRaisesRegex(ValueError,'after envelope repair'):
                verify_cues('writer','staged.mp3',expected,repair=True)
        with patch('subprocess.check_output',side_effect=[error,json.dumps({'cues':[dict(expected[0],ms=16001)]})]), patch('vdjautoq.safety.repair_markers',return_value=True):
            with self.assertRaisesRegex(ValueError,'differs'):
                verify_cues('writer','staged.mp3',expected,repair=True)

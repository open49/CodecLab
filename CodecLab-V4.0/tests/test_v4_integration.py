import json
import tempfile
import unittest
from pathlib import Path

from core.av1_trace import inspect_av1
from core.batch import batch, decoded_digest
from core.decoder_side_data import inspect_blocks
from core.engine import analyze, frame, run, tool
from core.hm_engine import decode_hm
from core.raw_video import decode_native
from core.session import load_session, save_session
from core.verification import coverage, frame_report


def encode_fixtures(root):
    files = {}
    codecs = {
        'h264': ('avc.mp4', 'libx264', 'yuv420p', ['-bf', '2']),
        'hevc': ('hevc.265', 'libx265', 'yuv420p10le',
                 ['-x265-params', 'pools=1:frame-threads=1:bframes=2:repeat-headers=1']),
        'vp9': ('vp9.ivf', 'libvpx-vp9', 'yuv420p',
                ['-deadline', 'good', '-cpu-used', '4', '-aq-mode', '1', '-b:v', '180k']),
        'av1': ('av1.ivf', 'libaom-av1', 'yuv420p',
                ['-cpu-used', '8', '-lag-in-frames', '10', '-crf', '28']),
    }
    for codec, (name, encoder, fmt, options) in codecs.items():
        path = root / name
        size = '96x64' if codec == 'av1' else '160x128'
        run('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', f'testsrc2=size={size}:rate=5',
                       '-frames:v', '10', '-pix_fmt', fmt, '-c:v', encoder,
                       '-threads', '2', *options, path])
        files[codec] = path
    return files


class RealCodecTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        directory = tempfile.TemporaryDirectory()
        cls.addClassCleanup(directory.cleanup)
        cls.root = Path(directory.name)
        cls.files = encode_fixtures(cls.root)

    def test_header_decode_and_native_pixel_all_four_codecs(self):
        names = {'h264': 'nal_unit_type', 'hevc': 'nal_unit_type',
                 'vp9': 'frame_marker', 'av1': 'obu_type'}
        for codec, path in self.files.items():
            with self.subTest(codec=codec):
                result = analyze(path)
                self.assertEqual(result['stream']['codec_name'], codec)
                self.assertEqual(len(result['frames']), 10)
                self.assertTrue(any(f['name'] == names[codec] and f['bits']
                                    for g in result['headers'] for f in g['fields']))
                self.assertTrue(frame(path, 9).startswith(b'\x89PNG'))
                layout, planes = decode_native(result, 9)
                self.assertEqual(layout.depth, 10 if codec == 'hevc' else 8)
                self.assertEqual(layout.inspect(planes, 4, 4)['Y'], int(planes['Y'][4, 4]))

    def test_real_hm_cabac_and_session(self):
        result = analyze(self.files['hevc'])
        result['hm_blocks'], result['cabac'] = decode_hm(
            tool('TAppDecoder'), result['path'], result['frames'], include_cabac=True)
        self.assertEqual(len(result['hm_blocks']), 10)
        self.assertEqual(len(result['cabac']['frames']), 10)
        report = frame_report(result, 0)
        bins = report['decoder_observations']['cabac_logical_bins']
        self.assertEqual(bins['regular'], bins['mps'] + bins['lps'])
        self.assertGreater(bins['regular'] + bins['bypass'], 0)
        self.assertIn('ideal_entropy_issue_cycles_at_1_bin_per_cycle', report['workload_estimates'])
        session = self.root / 'hevc.codecproj'
        save_session(session, result, {'index': 2, 'mode': 'CABAC Total'})
        restored, state = load_session(session)
        self.assertEqual(restored['cabac'], result['cabac'])
        self.assertEqual(state['index'], 2)

    def test_avc_motion_and_vp9_segmentation(self):
        avc = inspect_blocks(analyze(self.files['h264']))
        self.assertEqual(len(avc['0']['blocks']), 80)
        self.assertTrue(any(r['motion_vectors'] for r in avc.values()))
        self.assertTrue(all(v['motion_scale'] > 0 for r in avc.values() for v in r['motion_vectors']))
        result = analyze(self.files['vp9'])
        self.assertTrue(any(f['name'] == 'segmentation_enabled' and f['value'] == 1
                            for h in result['headers'] for f in h['fields']))
        vp9 = inspect_blocks(result)
        self.assertTrue(any(r['blocks'] for r in vp9.values()))
        self.assertTrue(all(0 <= b['quantizer'] <= 255 for r in vp9.values() for b in r['blocks']))

    def test_av1_coding_grid_entropy_and_end_context(self):
        result = analyze(self.files['av1'])
        inferred = [f for g in result['headers'] for f in g['fields'] if f['origin'] == 'trace_inferred']
        self.assertTrue(any(f['name'] == 'tile_rows_log2' and not f['bits'] for f in inferred))
        signaled_tile_rows = sum(f['name'] == 'tile_rows_log2' and bool(f['bits'])
                                 for g in result['headers'] for f in g['fields'])
        self.assertEqual(sum(coverage(result)['fields'].get('tile_rows_log2', {}).values()), signaled_tile_rows)
        records = inspect_av1(result)
        self.assertEqual(len(records), len(result['frames']))
        result['decoder_blocks'] = records
        report = frame_report(result, 0)
        observed = report['decoder_observations']
        self.assertGreater(observed['exported_block_count'], 0)
        self.assertGreater(observed['entropy_accounting']['binary_calls'], 0)
        self.assertEqual(len(observed['skip_txfm_context_cdf']), 3)
        self.assertTrue(any(b['ref0'] > 0 for record in records.values() for b in record['blocks']))

    def test_batch_pass_fail_and_error(self):
        r = analyze(self.files['av1'])
        self.assertEqual(len(decoded_digest(r)), 64)
        manifest = self.root / 'batch.json'
        manifest.write_text(json.dumps({'version': 1, 'cases': [
            {'path': 'av1.ivf', 'expect': {'codec': 'av1', 'decoded_sha256': decoded_digest(r),
                                          'deep_minimum': {'blocks': 1, 'cdf_pictures': 1}}},
            {'path': 'avc.mp4', 'expect': {'frame_count': 0}},
            {'path': 'hevc.265'},
            {'path': 'missing.file', 'expect': {'frame_count': 0}},
        ]}), encoding='utf-8')
        self.assertEqual([r['status'] for r in batch(manifest)], ['PASS', 'FAIL', 'ANALYZED', 'ERROR'])

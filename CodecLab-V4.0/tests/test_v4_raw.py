import tempfile
import unittest
from pathlib import Path

import numpy as np

from core.raw_video import DEPTHS, FORMATS, Layout, compare, preview, read_raw


class RawFormats(unittest.TestCase):
    def test_all_layouts_and_depths_with_odd_size(self):
        for fmt in FORMATS:
            required = {'P010': (10,), 'NV12': (8,), 'NV21': (8,)}.get(fmt, DEPTHS)
            for depth in required:
                for order in ('little', 'big'):
                    with self.subTest(fmt=fmt, depth=depth, order=order):
                        layout = Layout(5, 3, fmt, depth, order)
                        stored = layout.peak << 6 if fmt == 'P010' else layout.peak
                        values = np.full(layout.frame_bytes // layout.dtype.itemsize, stored, dtype=layout.dtype)
                        planes = layout.unpack(values.tobytes())
                        values = layout.inspect(planes, 4, 2)
                        self.assertTrue(all(values[k] == layout.peak for k in planes))
                        self.assertEqual(preview(layout, planes).shape, (3, 5, 3))

    def test_component_order_and_p010_alignment(self):
        for fmt, packed in [('NV12', [11, 22]), ('NV21', [22, 11])]:
            layout = Layout(2, 2, fmt)
            pixel = layout.inspect(layout.unpack(bytes([1, 2, 3, 4, *packed])), 1, 1)
            self.assertEqual((pixel['Y'], pixel['Cb'], pixel['Cr']), (4, 11, 22))
        for fmt in ('ARGB', 'RGBA', 'BGRA', 'RGB'):
            layout = Layout(1, 1, fmt)
            pixel = layout.inspect(layout.unpack(bytes(range(len(fmt)))), 0, 0)
            self.assertEqual([pixel[k] for k in fmt], list(range(len(fmt))))
        ten_bit = Layout(2, 2, 'P010', 10)
        with self.assertRaisesRegex(ValueError, 'padding'):
            ten_bit.unpack(b'\x01\x00' * 6)

    def test_strict_frame_size_and_native_metrics(self):
        layout = Layout(2, 2, 'YUV400')
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / 'luma.yuv'
            path.write_bytes(b'\x06' * 4 + b'\x07' * 4)
            self.assertEqual(read_raw(path, layout, 1)['Y'][1, 1], 7)
            exact = read_raw(path, layout, 1)
            report = compare(layout, exact, layout, exact)['Y']
            self.assertEqual((report['psnr_db'], report['ssim']), ('inf', 1.0))
            different = compare(layout, exact, layout, read_raw(path, layout, 0))['Y']
            self.assertEqual(different['mismatches_over_tolerance'], 4)
            self.assertAlmostEqual(different['psnr_db'], 48.1308036)
            self.assertEqual(different['first_mismatches'][0], dict(x=0, y=0, a=7, b=6))
            path.write_bytes(b'\x06' * 5)
            with self.assertRaisesRegex(ValueError, 'partial'):
                read_raw(path, layout, 0)

"""Tightly packed integer video surfaces, inspected in their native sample domain."""
import math
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np

FORMATS = ('YUV400', 'YUV420', 'YUV422', 'YUV444', 'NV12', 'NV21', 'P010',
           'RGB', 'ARGB', 'RGBA', 'BGRA', 'BGR')
SUBSAMPLING = {'YUV420': (2, 2), 'YUV422': (2, 1), 'YUV444': (1, 1),
               'NV12': (2, 2), 'NV21': (2, 2), 'P010': (2, 2)}
DEPTHS = (8, 9, 10, 12, 14, 16)


@dataclass(frozen=True)
class Layout:
    width: int
    height: int
    format: str
    depth: int = 8
    endian: str = 'little'

    def __post_init__(self):
        if self.width <= 0 or self.height <= 0 or self.format not in FORMATS:
            raise ValueError('Invalid size or pixel format')
        if self.depth not in DEPTHS or self.endian not in ('little', 'big'):
            raise ValueError('Invalid depth or byte order')
        required = {'NV12': 8, 'NV21': 8, 'P010': 10}.get(self.format)
        if required and self.depth != required:
            raise ValueError(f'{self.format} requires {required}-bit samples')

    @property
    def dtype(self):
        if self.depth == 8:
            return np.dtype('u1')
        return np.dtype('<u2' if self.endian == 'little' else '>u2')

    @property
    def sampling(self):
        return SUBSAMPLING.get(self.format, (1, 1))

    @property
    def chroma_size(self):
        sx, sy = self.sampling
        return (self.width + sx - 1) // sx, (self.height + sy - 1) // sy

    @property
    def frame_bytes(self):
        luma = self.width * self.height
        if self.format in SUBSAMPLING:
            cw, ch = self.chroma_size
            return (luma + 2 * cw * ch) * self.dtype.itemsize
        channels = 1 if self.format == 'YUV400' else len(self.format)
        return luma * channels * self.dtype.itemsize

    @property
    def peak(self):
        return (1 << self.depth) - 1

    def unpack(self, data):
        if len(data) != self.frame_bytes:
            raise ValueError(f'Expected exactly {self.frame_bytes} bytes for this frame')
        values = np.frombuffer(data, self.dtype)
        if self.format == 'P010':
            if np.any(values & 63):
                raise ValueError('P010 contains nonzero low padding bits')
            values = values >> 6
        elif self.depth not in (8, 16) and np.any(values > self.peak):
            raise ValueError('Sample exceeds the configured bit depth (expected low-bit alignment)')
        if not self.format.startswith('YUV') and self.format not in SUBSAMPLING:
            packed = values.reshape(self.height, self.width, len(self.format))
            return {name: packed[:, :, i] for i, name in enumerate(self.format)}
        luma = self.width * self.height
        planes = {'Y': values[:luma].reshape(self.height, self.width)}
        if self.format != 'YUV400':
            cw, ch = self.chroma_size
            rest = values[luma:]
            if self.format in ('NV12', 'NV21', 'P010'):
                chroma = rest.reshape(ch, cw, 2)
                order = ('Cr', 'Cb') if self.format == 'NV21' else ('Cb', 'Cr')
                planes.update({name: chroma[:, :, i] for i, name in enumerate(order)})
            else:
                planes.update(Cb=rest[:cw * ch].reshape(ch, cw), Cr=rest[cw * ch:].reshape(ch, cw))
        return planes

    def inspect(self, planes, x, y):
        if not (0 <= x < self.width and 0 <= y < self.height):
            raise ValueError('Pixel is outside the frame')
        sx, sy = self.sampling
        out = dict(x=x, y=y, bit_depth=self.depth)
        if 'Cb' in planes:
            out.update(chroma_x=x // sx, chroma_y=y // sy)
        for name, plane in planes.items():
            out[name] = int(plane[y // sy, x // sx] if name in ('Cb', 'Cr') else plane[y, x])
        return out


def native_layout(fmt, width, height):
    packed = {'rgb24': 'RGB', 'bgr24': 'BGR', 'argb': 'ARGB', 'rgba': 'RGBA', 'bgra': 'BGRA'}
    if fmt in packed or fmt in ('nv12', 'nv21'):
        return Layout(width, height, packed.get(fmt, fmt.upper()))
    if match := re.fullmatch(r'p010(le|be)', fmt or ''):
        return Layout(width, height, 'P010', 10, 'little' if match[1] == 'le' else 'big')
    if match := re.fullmatch(r'(rgb48|bgr48|rgba64|bgra64)(le|be)', fmt or ''):
        return Layout(width, height, match[1][:-2].upper(), 16,
                      'little' if match[2] == 'le' else 'big')
    match = re.fullmatch(r'(?:yuvj?(420|422|444)p|gray)(?:(9|10|12|14|16)(le|be))?', fmt or '')
    if not match:
        raise ValueError(f'Native pixel layout {fmt!r} is unavailable')
    return Layout(width, height, 'YUV' + (match[1] or '400'), int(match[2] or 8),
                  'big' if match[3] == 'be' else 'little')


def read_raw(path, layout, index):
    with Path(path).open('rb') as stream:
        frames, extra = divmod(stream.seek(0, 2), layout.frame_bytes)
        if extra or not 0 <= index < frames:
            raise ValueError('Raw file has a partial frame, or the frame index is out of range')
        stream.seek(layout.frame_bytes * index)
        return layout.unpack(stream.read(layout.frame_bytes))


def decode_native(result, index, cache=None):
    from core.engine import run
    frame = result['frames'][index]
    fmt = frame['pix_fmt']
    layout = native_layout(fmt, int(frame['width']), int(frame['height']))

    def load():
        return run('ffmpeg', ['-v', 'error', '-i', result['path'], '-map', '0:v:0',
                              '-vf', f'select=eq(n\\,{index})', '-frames:v', '1',
                              '-pix_fmt', '+' + fmt, '-threads:v', '1',
                              '-f', 'rawvideo', '-']).stdout

    key = (result['path'], result.get('source_sha256'), index, fmt, layout.width, layout.height)
    data = load() if cache is None else cache.get(key, load)
    return layout, layout.unpack(data)


def _ssim(a, b, peak):
    """Mean uniform-window SSIM over disjoint 8×8 windows, including edge windows."""
    h, w = a.shape
    count = 0
    score = 0.0
    c1 = (.01 * peak) ** 2
    c2 = (.03 * peak) ** 2
    for y0, y1, bh in ((0, h - h % 8, 8), (h - h % 8, h, h % 8)):
        for x0, x1, bw in ((0, w - w % 8, 8), (w - w % 8, w, w % 8)):
            if y1 == y0 or x1 == x0:
                continue
            shape = ((y1 - y0) // bh, bh, (x1 - x0) // bw, bw)
            x = a[y0:y1, x0:x1].reshape(shape)
            y = b[y0:y1, x0:x1].reshape(shape)
            mx, my = x.mean((1, 3)), y.mean((1, 3))
            vx = (x * x).mean((1, 3)) - mx * mx
            vy = (y * y).mean((1, 3)) - my * my
            cov = (x * y).mean((1, 3)) - mx * my
            s = ((2 * mx * my + c1) * (2 * cov + c2)) / ((mx * mx + my * my + c1) * (vx + vy + c2))
            score += float(s.sum())
            count += s.size
    return score / count


def compare(layout, a, other_layout, b, tolerance=0):
    if (layout.width, layout.height, layout.depth, layout.sampling) != (
            other_layout.width, other_layout.height, other_layout.depth, other_layout.sampling):
        raise ValueError('Dimensions, bit depth and component sampling must match')
    if set(a) != set(b):
        raise ValueError('Component sets must match')
    if not 0 <= tolerance <= layout.peak:
        raise ValueError('Tolerance outside the sample range')
    results = {}
    for channel, plane in sorted(a.items()):
        left, right = plane.astype(np.float64), b[channel].astype(np.float64)
        error = np.abs(left - right)
        exceeds = error > tolerance
        mse = float(np.mean(error * error))
        positions = np.flatnonzero(exceeds)
        points = [dict(x=int(x), y=int(y), a=int(left[y, x]), b=int(right[y, x]))
                  for y, x in zip(*np.unravel_index(positions[:16], plane.shape))]
        results[channel] = dict(
            samples=plane.size, mismatches_over_tolerance=int(positions.size),
            first_mismatches=points, max_abs_error=int(error.max()),
            mse=mse, psnr_db=10 * math.log10(layout.peak ** 2 / mse) if mse else 'inf',
            ssim=_ssim(left, right, layout.peak))
    return results


def preview(layout, planes, matrix='BT.709', full_range=False):
    """8-bit RGB preview only. All inspection uses the original planes."""
    if 'Y' not in planes:
        rgb = np.stack([planes[c] for c in 'RGB'], axis=-1).astype(np.float64)
        return np.ascontiguousarray(np.rint(rgb * (255 / layout.peak)).astype('u1'))
    scale = 1 << (layout.depth - 8)
    offset = 0 if full_range else 16 * scale
    y = (planes['Y'].astype(np.float64) - offset) / (layout.peak if full_range else 219 * scale)
    if 'Cb' not in planes:
        rgb = np.repeat(y[:, :, None], 3, axis=2)
    else:
        sx, sy = layout.sampling
        cb, cr = [((planes[c].astype(np.float64) - 128 * scale) /
                   (layout.peak if full_range else 224 * scale)).repeat(sy, 0).repeat(sx, 1)
                  [:layout.height, :layout.width] for c in ('Cb', 'Cr')]
        kr, kb = {'BT.601': (.299, .114), 'BT.709': (.2126, .0722), 'BT.2020': (.2627, .0593)}[matrix]
        r, b = y + 2 * (1 - kr) * cr, y + 2 * (1 - kb) * cb
        g = (y - kr * r - kb * b) / (1 - kr - kb)
        rgb = np.stack([r, g, b], axis=-1)
    return np.ascontiguousarray(np.rint(np.clip(rgb, 0, 1) * 255).astype('u1'))

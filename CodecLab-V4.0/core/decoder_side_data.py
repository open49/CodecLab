"""Read FFmpeg decoder exports via PyAV for AVC and VP9."""
from fractions import Fraction
from struct import Struct

from av import library_versions, open as open_media

PARAMS = Struct('<I4xQQii8i')
BLOCK = Struct('<5i')
TYPES = {'vp9': 0, 'h264': 1}


def quantizers(payload, codec):
    # AVVideoEncParams ABI in the pinned PyAV Windows x64 wheel.
    if library_versions['libavutil'][0] != 61 or len(payload) < PARAMS.size:
        raise ValueError('Unsupported or truncated FFmpeg video encoding side data')
    count, offset, stride, kind, base, *deltas = PARAMS.unpack_from(payload)
    if kind != TYPES[codec]:
        raise ValueError('Unexpected decoder side-data codec type')
    if count and (offset < PARAMS.size or stride != BLOCK.size or offset + count * stride != len(payload)):
        raise ValueError('Unexpected FFmpeg block layout')
    blocks = []
    for i in range(count):
        x, y, w, h, delta = BLOCK.unpack_from(payload, offset + i * stride)
        if w <= 0 or h <= 0:
            raise ValueError('Invalid decoder block geometry')
        value = base + delta
        if codec == 'vp9':
            value = max(0, min(255, value))
        blocks.append(dict(x=x, y=y, w=w, h=h, quantizer=value, delta=delta))
    return dict(base_quantizer=base,
                component_deltas=dict(zip(('Y', 'Cb', 'Cr'), [deltas[i:i + 2] for i in (0, 2, 4)])),
                blocks=blocks)


def inspect_blocks(result):
    codec = result['stream'].get('codec_name')
    if codec not in TYPES:
        raise ValueError('FFmpeg block side data is supported for AVC and VP9')
    reference = result['frames']
    observations = {}
    with open_media(result['path']) as media:
        stream = media.streams.video[0]
        if stream.codec_context.name != codec:
            raise ValueError('Unexpected decoder for the bitstream')
        stream.codec_context.options = {'export_side_data': 'venc_params+mvs', 'err_detect': 'explode'}
        stream.codec_context.thread_count = 1
        seen = 0
        for idx, frame in enumerate(media.decode(stream)):
            if idx >= len(reference):
                raise ValueError('Decoder/FFprobe frame count mismatch')
            seen += 1
            ref = reference[idx]
            if (frame.width, frame.height, frame.format.name) != (
                    ref.get('width'), ref.get('height'), ref.get('pix_fmt')):
                raise ValueError(f'Decoder/FFprobe format or geometry mismatch at picture {idx}')
            if frame.is_corrupt:
                raise ValueError(f'Decoder flagged corrupt picture {idx}')
            if ref.get('pts') not in (None, 'N/A') and frame.pts is not None:
                if frame.pts * frame.time_base != int(ref['pts']) * Fraction(result['stream']['time_base']):
                    raise ValueError(f'Decoder/FFprobe timestamp mismatch at picture {idx}')
            types = {1: 'I', 2: 'P', 3: 'B', 4: 'S', 5: 'i', 6: 'p', 7: 'b'}
            if ref.get('pict_type') and types.get(int(frame.pict_type)) != ref['pict_type']:
                raise ValueError(f'Decoder/FFprobe picture type mismatch at picture {idx}')
            record = {'source': 'FFmpeg decoder side data via PyAV', 'motion_vectors': []}
            for side in frame.side_data.values():
                if side.type.name == 'VIDEO_ENC_PARAMS':
                    record.update(quantizers(bytes(side), codec))
                elif side.type.name == 'MOTION_VECTORS':
                    record['motion_vectors'] = [
                        dict(x=mv.dst_x - mv.w // 2, y=mv.dst_y - mv.h // 2,
                             w=mv.w, h=mv.h, dst_x=mv.dst_x, dst_y=mv.dst_y,
                             motion_x=mv.motion_x, motion_y=mv.motion_y,
                             motion_scale=mv.motion_scale, source_direction=mv.source)
                        for mv in side if mv.motion_scale
                    ]
            observations[str(idx)] = record
    if seen != len(reference) or not seen:
        raise ValueError('Decoder/FFprobe frame count mismatch')
    if not any('base_quantizer' in r or r['motion_vectors'] for r in observations.values()):
        raise ValueError('The decoder exported no block or quantizer data')
    return observations

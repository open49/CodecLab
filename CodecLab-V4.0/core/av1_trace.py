"""Map libaom inspection records to visible pictures from the same bitstream."""
import subprocess
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

from core.engine import run, tool

BLOCK_FIELDS = ('x', 'y', 'w', 'h', 'mode', 'skip_txfm', 'segment_id', 'quantizer',
                'ref0', 'ref1', 'mvx0', 'mvy0', 'mvx1', 'mvy1', 'cdef_y_strength_code',
                'mbmi_tx_size_code')


def parse_trace(lines, frames):
    items = iter(lines)
    if next(items, '').strip() != 'CODECLAB_AV1,2':
        raise ValueError('Unsupported libaom trace version')
    ordinal = 0
    display = 0
    current = None
    grid = None
    records = {}
    completed = False
    for line in items:
        tag, *raw = line.strip().split(',')
        values = [int(v) for v in raw]
        if tag == 'CDF':
            if current is None or len(values) != 4:
                raise ValueError('Malformed AV1 CDF record')
            if current:
                context, inverse, terminal, adaptation_count = values
                snapshots = current['skip_txfm_context_cdf']
                if context != len(snapshots) or not 0 <= inverse <= 32768 or terminal or not 0 <= adaptation_count <= 32:
                    raise ValueError('Invalid libaom inverse CDF')
                snapshots.append(dict(context=context, inverse_cdf_q15=inverse,
                                      probability_of_zero=(32768 - inverse) / 32768,
                                      adaptation_count=adaptation_count))
            continue
        if tag == 'BLOCK':
            if current is None or len(values) != len(BLOCK_FIELDS):
                raise ValueError('Unbound AV1 block')
            if not current:
                continue
            x, y, w, h = values[:4]
            if min(x, y) < 0 or min(w, h) <= 0 or any(v % 4 for v in (x, y, w, h)):
                raise ValueError('Invalid AV1 coding grid')
            region = grid[y // 4:(y + h) // 4, x // 4:(x + w) // 4]
            if not region.size or np.any(region):
                raise ValueError('Overlapping or out-of-bounds AV1 block')
            region[:] = True
            current['blocks'].append(dict(zip(BLOCK_FIELDS, values)))
            continue
        if grid is not None and (not np.all(grid) or len(current['skip_txfm_context_cdf']) != 3):
            raise ValueError('Incomplete AV1 block grid or skip-transform CDF snapshot')
        current, grid = None, None
        if not values or values[0] != ordinal:
            raise ValueError('AV1 unit sequence mismatch')
        if tag == 'END' and len(values) == 1:
            completed = True
            break
        ordinal += 1
        if tag == 'EXISTING' and len(values) == 1:
            if display >= len(frames):
                raise ValueError('Unexpected AV1 show-existing output')
            records[str(display)] = {'source': 'libaom reference decoder',
                                     'show_existing_frame': True, 'blocks': []}
            display += 1
            continue
        if tag != 'FRAME' or len(values) != 10:
            raise ValueError('Malformed AV1 frame record')
        _, visible, kind, w, h, upscaled, base, binary, multi, usage = values
        if visible not in (0, 1) or not 0 <= base <= 255 or min(w, h, upscaled) <= 0:
            raise ValueError('Invalid AV1 frame values')
        if not visible:
            current = {}
            continue
        if display >= len(frames):
            raise ValueError('Unexpected AV1 visible picture')
        reference = frames[display]
        # AV1 INTRA_ONLY may be called I or P by the decoder wrapper.
        allowed_types = {0: ('I',), 1: ('P', 'B'), 2: ('I', 'P'), 3: ('P', 'I')}
        if (reference.get('width'), reference.get('height')) != (upscaled, h) or (
                reference.get('pict_type') not in allowed_types.get(kind, ())):
            raise ValueError(f'libaom/FFprobe picture mapping mismatch at display frame {display}')
        current = {'source': 'libaom reference decoder', 'blocks': [], 'base_quantizer': base,
                   'coded_width': w, 'coded_height': h, 'upscaled_width': upscaled,
                   'skip_txfm_context_cdf': [],
                   'entropy_accounting': {'binary_calls': binary, 'multisymbol_calls': multi,
                                          'estimated_eighth_bits': usage}}
        grid = np.zeros(((h + 3) // 4, (w + 3) // 4), dtype=bool)
        records[str(display)] = current
        display += 1
    if not completed or any(line.strip() for line in items) or not display or display != len(frames):
        raise ValueError('Incomplete AV1 trace or display count mismatch')
    return records


def inspect_av1(result):
    if any(f['name'] == 'spatial_id' and f['value'] != 0
           for group in result['headers'] for f in group['fields']):
        raise ValueError('AV1 deep inspection is limited to a single spatial layer')
    with TemporaryDirectory() as temp:
        ivf = Path(temp) / 'input.ivf'
        log = Path(temp) / 'trace.csv'
        run('ffmpeg', ['-v', 'error', '-xerror', '-i', result['path'], '-map', '0:v:0',
                       '-c:v', 'copy', '-f', 'ivf', ivf])
        with log.open('wb') as output:
            process = subprocess.run([tool('CodecLabAv1'), 'input.ivf'], cwd=temp, stdout=output,
                                     stderr=subprocess.PIPE, timeout=1800,
                                     creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0))
        if process.returncode:
            raise RuntimeError(process.stderr.decode(errors='replace')[-3000:] or 'AV1 trace failed')
        with log.open(encoding='utf-8') as lines:
            return parse_trace(lines, result['frames'])

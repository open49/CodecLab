"""Batch verification using explicit JSON expectations."""
import hashlib
import json
from pathlib import Path

from core.engine import analyze, run
from core.verification import coverage


def decoded_digest(result):
    # FFmpeg hashes the native raw video bytes across all display frames.
    formats = {frame.get('pix_fmt') for frame in result['frames']}
    geometries = {(f.get('width'), f.get('height')) for f in result['frames']}
    if len(formats) != 1 or None in formats or len(geometries) != 1:
        raise ValueError('Decoded digest requires constant frame size and native pixel format')
    fmt = next(iter(formats))
    output = run('ffmpeg', ['-v', 'error', '-xerror', '-i', result['path'], '-map', '0:v:0',
                            '-c:v', 'rawvideo', '-pix_fmt', '+' + fmt, '-threads:v', '1',
                            '-fps_mode', 'passthrough', '-f', 'hash', '-hash', 'SHA256', '-']).stdout
    algo, _, digest = output.decode('ascii').strip().partition('=')
    if algo != 'SHA256' or len(digest) != hashlib.sha256().digest_size * 2:
        raise RuntimeError('FFmpeg did not return a SHA-256 frame digest')
    return digest


def deep_counts(result):
    codec = result['stream']['codec_name']
    if codec == 'hevc':
        from core.cabac import total
        from core.engine import tool
        from core.hm_engine import decode_hm
        if not result.get('hm_eligible'):
            raise ValueError('HEVC deep checks require Annex B')
        blocks, entropy = decode_hm(tool('TAppDecoder'), result['path'], result['frames'],
                                    include_cabac=True)
        counts = {'blocks': sum(map(len, blocks.values()))}
        if entropy:
            counts['cabac_bins'] = total(entropy['stream_counts'])
        return counts
    if codec == 'av1':
        from core.av1_trace import inspect_av1
        records = inspect_av1(result).values()
        return {
            'blocks': sum(len(item['blocks']) for item in records),
            'cdf_pictures': sum(bool(item.get('skip_txfm_context_cdf')) for item in records),
        }
    from core.decoder_side_data import inspect_blocks
    records = inspect_blocks(result).values()
    counts = {'blocks': sum(len(item.get('blocks', [])) for item in records)}
    if codec == 'h264':
        counts['motion_vectors'] = sum(len(item['motion_vectors']) for item in records)
    return counts


def check(result, expected, observed=None):
    actual = {
        'codec': result['stream'].get('codec_name'), 'pixel_format': result['stream'].get('pix_fmt'),
        'width': result['stream'].get('width'), 'height': result['stream'].get('height'),
        'frame_count': len(result['frames']), 'source_sha256': result.get('source_sha256'),
    }
    if 'decoded_sha256' in expected:
        actual['decoded_sha256'] = decoded_digest(result)
    unknown = set(expected) - set(actual) - {'syntax', 'frame_types', 'deep_minimum'}
    if unknown:
        raise ValueError('Unknown expectation fields: ' + ', '.join(sorted(unknown)))
    failures = []
    for name, value in actual.items():
        if name in expected and expected[name] != value:
            failures.append(dict(field=name, expected=expected[name], observed=value))
    if 'frame_types' in expected:
        sequence = [f.get('pict_type') for f in result['frames']]
        if expected['frame_types'] != sequence:
            failures.append(dict(field='frame_types', expected=expected['frame_types'], observed=sequence))
    if 'deep_minimum' in expected:
        minimums = expected['deep_minimum']
        if not isinstance(minimums, dict) or not minimums or any(
                type(value) is not int or value < 1 for value in minimums.values()):
            raise ValueError('deep_minimum requires metric names with positive integer minima')
        measured = deep_counts(result)
        for name, minimum in minimums.items():
            if name not in measured:
                raise ValueError(f'Deep metric {name!r} is unavailable for this stream')
            if measured[name] < minimum:
                failures.append(dict(field=name, minimum=minimum, observed=measured[name]))
    if observed is None:
        observed = coverage(result)
    for rule in expected.get('syntax', []):
        if set(rule) != {'name', 'value', 'min_occurrences'} or type(rule['min_occurrences']) is not int or rule['min_occurrences'] < 0:
            raise ValueError('Syntax rule requires name, integer value and nonnegative min_occurrences')
        if not isinstance(rule['name'], str) or type(rule['value']) is not int:
            raise ValueError('Invalid syntax rule name or value')
        name, value, minimum = rule['name'], rule['value'], rule['min_occurrences']
        occurrences = observed['fields'].get(name, {}).get(value, 0)
        if (minimum == 0 and occurrences != 0) or occurrences < minimum:
            failures.append(dict(field=name, value=value, min_occurrences=minimum, observed=occurrences))
    return failures


def batch(manifest):
    location = Path(manifest).resolve()
    body = json.loads(location.read_text(encoding='utf-8-sig'))
    if body.get('version') != 1 or not isinstance(body.get('cases'), list) or not body['cases']:
        raise ValueError('Expected a version 1 manifest with a nonempty cases array')
    reports = []
    for case in body['cases']:
        label = case.get('path') if isinstance(case, dict) else None
        try:
            if not isinstance(label, str) or not label:
                raise ValueError('Case path must be a nonempty string')
            expected = case.get('expect', {})
            if not isinstance(expected, dict):
                raise ValueError('Case expect must be an object')
            result = analyze(location.parent / label)
            observed = coverage(result)
            failures = check(result, expected, observed)
            status = 'FAIL' if failures else ('PASS' if expected else 'ANALYZED')
            reports.append(dict(path=label, status=status, failures=failures,
                                warnings=result['warnings'], coverage=observed))
        except (OSError, TypeError, ValueError, RuntimeError, KeyError) as error:
            reports.append(dict(path=label, status='ERROR', error=str(error)))
    return reports

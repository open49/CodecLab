"""Reports retain the provenance and scope of each observation."""
import math
import re
from collections import Counter

from core.cabac import total

FILTER = re.compile(r'loop_filter|filter_level|deblock|sao_|cdef|restoration', re.I)
ENTROPY = re.compile(r'entropy_coding|cabac|cdf|frame_parallel|refresh_frame_context', re.I)


def frame_report(result, index):
    frame = result['frames'][index]
    headers = result['headers']
    if 'header_indices' in frame:
        selected = frame['header_indices']
    else:
        selected = [
            result['nals'][n]['header_index'] for n in frame.get('nal_indices', [])
            if 'header_index' in result['nals'][n]
        ]
        if 'first_slice_nal' in frame:
            # Resolve the PPS active at this picture, even when sent earlier.
            from core.rc2 import active_sets
            try:
                _, pps = active_sets(result, index)
            except (ValueError, KeyError, IndexError):
                pps = None
            if pps is not None:
                for nal in reversed(result['nals'][:frame['first_slice_nal'] + 1]):
                    j = nal.get('header_index')
                    if nal['type'] == 34 and nal.get('layer') == 0 and j is not None:
                        if {f['name']: f['value'] for f in headers[j]['fields']} == pps:
                            if j not in selected:
                                selected.append(j)
                            break
    report = {'display_index': index, 'signaled_header_fields': [],
              'decoder_observations': {}, 'workload_estimates': {}}
    for j in selected:
        group = headers[j]
        for field in group['fields']:
            if field.get('origin') != 'trace_inferred' and (FILTER.search(field['name']) or ENTROPY.search(field['name'])):
                report['signaled_header_fields'].append(
                    dict(field, section=group['name'], header_index=j,
                         category='loop filter' if FILTER.search(field['name']) else 'entropy')
                )
    blocks = result.get('hm_blocks', {}).get(str(index))
    if blocks:
        residual = Counter()
        vectors = {}
        for block in blocks:
            for unit in block.get('tu', []):
                residual['Y TU'] += 1
                residual['Y CBF=1'] += unit['cbf_luma'] == 1
                residual['Y transform skip=1'] += unit.get('transform_skip_luma') == 1
            for unit in block.get('chroma_tu', []):
                comp = unit['component']
                residual[f'{comp} TU'] += 1
                residual[f'{comp} CBF=1'] += unit['cbf'] == 1
                residual[f'{comp} transform skip=1'] += unit.get('transform_skip') == 1
            for unit in block.get('pu', []):
                for ref in ('l0', 'l1'):
                    dx, dy = unit.get('mvx_' + ref), unit.get('mvy_' + ref)
                    if dx is not None and dy is not None:
                        stats = vectors.setdefault(ref, {'count': 0, 'zero': 0, 'max_length_luma_px': 0})
                        stats['count'] += 1
                        stats['zero'] += (dx, dy) == (0, 0)
                        stats['max_length_luma_px'] = max(stats['max_length_luma_px'], math.hypot(dx, dy) / 4)
        report['decoder_observations'].update(
            source='instrumented HM', cu_count=len(blocks),
            residual_flags=dict(residual), final_motion_vectors=vectors)
    pic = (result.get('cabac') or {}).get('frames', {}).get(str(index))
    if pic:
        counts = pic['counts']
        report['decoder_observations']['cabac_logical_bins'] = counts
        peak = max((total(c) for c in pic['ctus'].values()), default=0)
        report['workload_estimates']['cabac_peak_ctu_bins'] = peak
        report['workload_estimates']['ideal_entropy_issue_cycles_at_1_bin_per_cycle'] = total(counts)
        report['workload_estimates']['assumption'] = (
            'One logical bin per cycle; no stalls, initialization, fetch, PCM or pipeline overhead. '
            'Model output, no ASIC measurement.')
    decoded = result.get('decoder_blocks', {}).get(str(index))
    if decoded is not None:
        observations = report['decoder_observations']
        observations.update({k: v for k, v in decoded.items() if k not in ('blocks', 'motion_vectors')})
        observed_blocks = decoded.get('blocks', [])
        observations['exported_block_count'] = len(observed_blocks)
        if observed_blocks:
            observations['quantizer_histogram'] = dict(Counter(b['quantizer'] for b in observed_blocks))
        if 'entropy_accounting' in decoded:
            observations['residual_skip_flags'] = dict(Counter(b['skip_txfm'] for b in observed_blocks))
            observations['cdef_luma_strength_codes'] = dict(Counter(
                b['cdef_y_strength_code'] for b in observed_blocks if b['cdef_y_strength_code'] >= 0))
            observations['inter_reference_slots'] = sum(
                (b['ref0'] > 0) + (b['ref1'] > 0) for b in observed_blocks)
            account = decoded['entropy_accounting']
            report['workload_estimates'].update(
                ideal_entropy_issue_cycles_at_1_call_per_cycle=account['binary_calls'] + account['multisymbol_calls'],
                assumption='One accounted libaom binary or multisymbol decode call per cycle; model only.')
        elif decoded.get('motion_vectors'):
            observations['motion_vector_count'] = len(decoded['motion_vectors'])
    return report


def coverage(result):
    fields = {}
    for group in result['headers']:
        for field in group['fields']:
            if field.get('origin') == 'trace_inferred':
                continue
            count = fields.setdefault(field['name'], Counter())
            count[field['value']] += 1
    return {'scope': 'observed signaled header values; absent fields are not inferred',
            'codec': result['stream'].get('codec_name'), 'fields': fields}

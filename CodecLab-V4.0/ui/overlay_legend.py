"""Colors shared by the painter and the visible legend."""
from PySide6.QtGui import QColor

OUTLINE = '#78f0b4'
SELECTED = '#ffffff'
PREDICTION = {'INTRA': '#ef4444', 'INTER': '#3b82f6', 'SKIP': '#eab308'}
SKIP = {0: '#334155', 1: PREDICTION['SKIP']}
MOTION = {'l0': '#60a5fa', 'l1': '#f87171'}
CHROMA = {'Cb': '#60a5fa', 'Cr': '#f87171'}
CABAC = {'CABAC Total': 'total_bins', 'CABAC Regular': 'regular',
         'CABAC Bypass': 'bypass', 'CABAC Termination': 'termination'}
TOPOLOGY = {'Slice': 'segment', 'Tile': 'tile', 'WPP': 'wpp_row'}


def heat(fraction, saturation):
    return QColor.fromHsvF((1 - min(1, max(0, fraction))) * .66, saturation, .95)


def topology_color(value):
    return QColor.fromHsv((value * 137) % 360, 180, 230)


def cabac_ceiling(rows, key):
    return max((row[key] for row in rows), default=0)


def legend(viewer):
    mode = viewer.mode
    swatches = []
    if mode == 'None':
        return 'Decoded picture with overlay disabled.', swatches
    description = {
        'CTU': 'Coding tree unit boundaries; labels are raster addresses.',
        'CU': 'Coding unit boundaries; labels are width × height in luma samples.',
        'PU': 'Prediction unit boundaries; labels are PU indices within a CU.',
        'TU': 'Luma transform unit boundaries; labels are transform depth.',
        'Intra': 'Luma intra mode index; 0 Planar, 1 DC, 2–34 angular.',
        'Intra Arrow': 'Arrows show angular prediction direction; Planar and DC use text.',
        'Decoder Blocks': 'Coding block boundaries exported by the selected decoder.',
    }.get(mode, '')
    if mode == 'Pred':
        swatches = [(color, label) for label, color in PREDICTION.items()]
    elif mode == 'Skip':
        swatches = [(color, f'Skip = {flag}') for flag, color in SKIP.items()]
    elif mode in ('QP', 'Decoder Quantizer'):
        low, high = (-12, 51) if mode == 'QP' else (
            (-36, 51) if viewer.codec == 'h264' else (0, 255))
        span = high - low
        swatches = [(heat((v - low) / span, .9).name(), f'{label} {v}') for v, label in
                    ((low, '≤'), ((low + high) // 2, '≈'), (high, '≥'))]
        description = ('HM luma QP' if mode == 'QP' else 'Decoder luma QP or qindex') + (
            '; colors saturate at the endpoints.')
    elif mode == 'Decoder Motion':
        labels = ('Negative source', 'Positive source') if viewer.codec == 'h264' else (
            'Reference slot 0', 'Reference slot 1')
        swatches = [(MOTION['l0'], labels[0]), (MOTION['l1'], labels[1])]
        description = 'Vector from the coded block center to the indicated reference position; dot at the end.'
        if not viewer.decoder_motion:
            return description + ' No vectors exported for this picture.', swatches
    elif mode in CABAC:
        peak = cabac_ceiling(viewer.cabac, CABAC[mode])
        swatches = [(heat(v / (peak or 1), .85).name(), str(v)) for v in sorted({0, peak // 2, peak})]
        description = 'Logical bins per CTU. Scale maximum is the current frame maximum.'
        if not viewer.cabac:
            return description + ' No CABAC data for this frame.', []
    elif mode in TOPOLOGY:
        values = sorted({r[TOPOLOGY[mode]] for r in viewer.topology} - {None})
        swatches = [(topology_color(v).name(), str(v)) for v in values[:8]]
        description = {'Slice': 'Slice segment index.', 'Tile': 'Tile index.',
                       'WPP': 'CTU row relative to its tile.'}[mode]
        if len(values) > 8:
            description += ' Other IDs are shown by enabling Labels or selecting a CTU.'
        if not values:
            return description + ' No records for this frame.', []
    elif mode.startswith('MV '):
        key = mode[-2:].lower()
        swatches = [(MOTION[key], key.upper())]
        description = 'Final HM motion vector (quarter-luma-sample units); a dot means zero.'
    elif mode in ('TU Cb', 'TU Cr'):
        swatches = [(CHROMA[mode[3:]], 'CBF = 1')]
        description = 'CBF = 0 uses the same hue at one-quarter of the chosen fill opacity.'
    if mode in ('Decoder Blocks', 'Decoder Quantizer') and not viewer.decoder_blocks:
        description += ' No block data for this picture.'
    if mode not in (*CABAC, *TOPOLOGY, 'Decoder Motion'):
        swatches.extend(((OUTLINE, 'Boundary'), (SELECTED, 'Selected')))
    return description, swatches

"""Native sample inspection and two-source comparison."""
import json
from dataclasses import asdict
from pathlib import Path

from PySide6.QtGui import QImage, QPixmap
from PySide6.QtWidgets import (
    QCheckBox, QComboBox, QDialog, QFileDialog, QFormLayout, QGroupBox, QHBoxLayout,
    QLabel, QPlainTextEdit, QPushButton, QSpinBox, QVBoxLayout,
)

from core.raw_video import DEPTHS, FORMATS, Layout, compare, decode_native, preview, read_raw
from core.engine import analyze
from core.session import fingerprint, load_session, save_session
from ui.frame_viewer import FrameViewer


class RawSource(QGroupBox):
    def __init__(self, title, allow_video=False):
        super().__init__(title)
        form = QFormLayout(self)
        self.path = None
        self.encoded = False
        self.file = QPushButton('Choose raw file…')
        self.file.clicked.connect(self.choose)
        form.addRow(self.file)
        if allow_video:
            video = QPushButton('Choose encoded video…')
            video.clicked.connect(self.choose_video)
            form.addRow(video)
        self.fields = {}
        for key, label, maximum, value in (
            ('width', 'Width', 32768, 1920), ('height', 'Height', 32768, 1080),
            ('frame', 'Frame index', 2147483647, 0),
        ):
            widget = QSpinBox()
            widget.setRange(0 if key == 'frame' else 1, maximum)
            widget.setValue(value)
            self.fields[key] = widget
            form.addRow(label, widget)
        self.options = {}
        for key, label, values in (('format', 'Layout', FORMATS), ('depth', 'Bit depth', DEPTHS),
                                   ('endian', 'Byte order', ('little', 'big'))):
            widget = QComboBox()
            widget.addItems(list(map(str, values)))
            self.options[key] = widget
            form.addRow(label, widget)
        self.options['format'].setCurrentText('YUV420')
        self.options['format'].currentTextChanged.connect(self.adjust_depth)

    def choose(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open raw surface', '', 'All files (*)')
        if path:
            self.set_path(path)

    def choose_video(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open encoded reference', '', 'All files (*)')
        if path:
            self.set_path(path, encoded=True)

    def set_path(self, path, encoded=False):
        self.path = path
        self.encoded = encoded
        self.file.setText(('Video · ' if encoded else 'Raw · ') + Path(path).name)
        self.file.setToolTip(path)
        for key, widget in self.fields.items():
            if key != 'frame':
                widget.setEnabled(not encoded)
        for widget in self.options.values():
            widget.setEnabled(not encoded)
        if not encoded:
            self.adjust_depth(self.options['format'].currentText())

    def adjust_depth(self, fmt):
        depth = {'NV12': '8', 'NV21': '8', 'P010': '10'}.get(fmt)
        if depth:
            self.options['depth'].setCurrentText(depth)
        self.options['depth'].setEnabled(depth is None)

    def layout(self):
        return Layout(self.fields['width'].value(), self.fields['height'].value(),
                      self.options['format'].currentText(), int(self.options['depth'].currentText()),
                      self.options['endian'].currentText())

    def configure(self, layout, index):
        for key, widget in self.fields.items():
            widget.setValue(index if key == 'frame' else getattr(layout, key))
        for key, widget in self.options.items():
            widget.setCurrentText(str(getattr(layout, key)))

    def read(self):
        if not self.path:
            raise ValueError('Choose a source file')
        if self.encoded:
            result = analyze(self.path)
            index = self.fields['frame'].value()
            if index >= len(result['frames']):
                raise ValueError('Reference frame index is out of range')
            return decode_native(result, index)
        layout = self.layout()
        return layout, read_raw(self.path, layout, self.fields['frame'].value())


class RawDialog(QDialog):
    def __init__(self, parent, primary=None):
        super().__init__(parent)
        self.setWindowTitle('Raw Video and Frame Comparison')
        self.resize(1080, 800)
        self.primary = primary
        self.loaded = {}
        layout = QVBoxLayout(self)
        config = QHBoxLayout()
        layout.addLayout(config)
        self.sources = {'A': RawSource('A · Source'), 'B': RawSource('B · Reference', allow_video=True)}
        for source in self.sources.values():
            config.addWidget(source)
        if primary:
            decoded_layout, _ = primary
            self.sources['A'].setTitle('A · Current decoded picture')
            self.sources['A'].configure(decoded_layout, parent.spin.value())
            self.sources['A'].setEnabled(False)
            self.sources['B'].configure(decoded_layout, parent.spin.value())
        controls = QHBoxLayout()
        layout.addLayout(controls)
        self.matrix = QComboBox()
        self.matrix.addItems(['BT.709', 'BT.601', 'BT.2020'])
        controls.addWidget(self.matrix)
        self.full = QCheckBox('Full-range preview')
        controls.addWidget(self.full)
        self.tolerance = QSpinBox()
        self.tolerance.setRange(0, 65535)
        controls.addWidget(QLabel('Mismatch tolerance'))
        controls.addWidget(self.tolerance)
        buttons = [('View A', lambda: self.show_source('A')), ('View B', lambda: self.show_source('B')),
                   ('Compare A/B', self.compare_sources)]
        if primary is None:
            buttons.extend((('Save raw session', self.save), ('Open raw session', self.restore)))
        for title, callback in buttons:
            button = QPushButton(title)
            button.clicked.connect(callback)
            controls.addWidget(button)
        self.viewer = FrameViewer()
        self.viewer.mode = 'None'
        self.viewer.pixel_clicked.connect(self.pixel)
        layout.addWidget(self.viewer, 3)
        self.detail = QLabel('Click the picture to read native channel values.')
        layout.addWidget(self.detail)
        self.output = QPlainTextEdit()
        self.output.setReadOnly(True)
        layout.addWidget(self.output, 2)
        self.visible_source = None

    def read(self, key):
        return self.primary if key == 'A' and self.primary is not None else self.sources[key].read()

    def draw(self, key, data):
        spec, planes = data
        rgb = preview(spec, planes, self.matrix.currentText(), self.full.isChecked())
        image = QImage(rgb.data, spec.width, spec.height, rgb.strides[0], QImage.Format.Format_RGB888)
        self.viewer.reset()
        self.viewer.set_frame(QPixmap.fromImage(image), [], (0, 0))
        self.loaded = {key: data}
        self.visible_source = key
        self.detail.setText(f'{key} · Click the picture to inspect native samples.')

    def show_source(self, key):
        try:
            self.draw(key, self.read(key))
            self.output.clear()
        except (OSError, ValueError, RuntimeError) as error:
            self.output.setPlainText(str(error))

    def pixel(self, xy):
        if xy is None or self.visible_source is None:
            return
        spec, planes = self.loaded[self.visible_source]
        values = spec.inspect(planes, *xy)
        text = ' | '.join(f'{k} {v} (0x{v:X})' if k in planes else f'{k} {v}' for k, v in values.items())
        self.detail.setText(f'{self.visible_source} · {text}')

    def compare_sources(self):
        try:
            a, b = self.read('A'), self.read('B')
            report = compare(*a, *b, tolerance=self.tolerance.value())
            self.draw('A', a)
            self.output.setPlainText(json.dumps(report, indent=2))
        except (OSError, ValueError, RuntimeError) as error:
            self.output.setPlainText(str(error))

    def save(self):
        path, _ = QFileDialog.getSaveFileName(self, 'Save raw session', 'raw.codecraw', 'Raw session (*.codecraw)')
        if not path:
            return
        try:
            a, b = self.sources.values()
            a.read()
            data = dict(path=a.path, stream={}, frames=[], nals=[], headers=[],
                        source_sha256=fingerprint(a.path), kind='raw')
            reference = None
            if b.path:
                if Path(path).resolve() == Path(b.path).resolve():
                    raise ValueError('Cannot overwrite the reference file')
                ref_layout, _ = b.read()
                reference = dict(path=b.path, sha256=fingerprint(b.path),
                                 layout=asdict(ref_layout), index=b.fields['frame'].value(), encoded=b.encoded)
            settings = dict(layout=asdict(a.layout()), index=a.fields['frame'].value(),
                            reference=reference, matrix=self.matrix.currentText(),
                            full=self.full.isChecked(), tolerance=self.tolerance.value())
            save_session(path, data, settings)
            self.output.setPlainText('Raw session saved.')
        except (OSError, ValueError, RuntimeError) as error:
            self.output.setPlainText(str(error))

    def restore(self):
        path, _ = QFileDialog.getOpenFileName(self, 'Open raw session', '', 'Raw session (*.codecraw)')
        if not path:
            return
        try:
            data, state = load_session(path)
            if data.get('kind') != 'raw':
                raise ValueError('Expected a raw analysis session')
            layout = Layout(**state['layout'])
            reference = state.get('reference')
            if reference:
                if fingerprint(reference['path']) != reference['sha256']:
                    raise ValueError('Reference SHA-256 mismatch')
                reference_layout = Layout(**reference['layout'])
            a, b = self.sources.values()
            a.set_path(data['path'])
            a.configure(layout, state['index'])
            if reference:
                b.set_path(reference['path'], reference.get('encoded', False))
                b.configure(reference_layout, reference['index'])
            else:
                b.path = None
                b.encoded = False
                b.file.setText('Choose raw file…')
                b.file.setToolTip('')
                for widget in (*b.fields.values(), *b.options.values()):
                    widget.setEnabled(True)
                b.adjust_depth(b.options['format'].currentText())
            self.matrix.setCurrentText(state['matrix'])
            self.full.setChecked(state['full'])
            self.tolerance.setValue(state['tolerance'])
            self.show_source('A')
        except (OSError, ValueError, RuntimeError, TypeError, KeyError) as error:
            self.output.setPlainText(str(error))

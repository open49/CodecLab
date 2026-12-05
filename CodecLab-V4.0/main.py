import sys,json,threading
from collections import OrderedDict
from pathlib import Path
from PySide6.QtCore import Qt,QThread,Signal,QSettings,QByteArray,QTimer
from PySide6.QtGui import QPixmap,QPainter,QColor,QShortcut,QKeySequence
from PySide6.QtWidgets import *
from core.engine import SUPPORTED, analyze, frame, tool
from core.rc2 import topology
from core.raw_video import decode_native
from core.batch import batch
from core.knowledge import explain
from core.verification import coverage, frame_report
from core.raw_cache import RawCache
from core.session import save_session,load_session
from core.final_stats import advanced_statistics,reference_indices
from ui.histogram import Histogram
from core.hm_engine import decode_hm
from core.cabac import ctu_overlay
from ui.cabac_dialog import CabacDialog
from core.block_statistics import geometry, statistics
from ui.frame_viewer import FrameViewer
from core.settings import DEFAULTS,MODES,normalized
from ui.settings_dialog import SettingsDialog
from ui.overlay_legend import legend
from ui.raw_dialog import RawDialog

ROOT = Path(__file__).resolve().parent


def native_pixel(result, index, x, y, cache):
    layout, planes = decode_native(result, index, cache)
    return layout.inspect(planes, x, y)

class Job(QThread):
    done=Signal(object); failed=Signal(str)
    def __init__(self,fn,*args): super().__init__(); self.fn=fn; self.args=args
    def run(self):
        try: self.done.emit(self.fn(*self.args))
        except Exception as e: self.failed.emit(str(e))

class Graph(QWidget):
    selected=Signal(int)
    def __init__(self): super().__init__(); self.frames=[]; self.index=0; self.setMinimumHeight(100)
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#161e2b'))
        if not self.frames:return
        sizes=[int(f.get('pkt_size') or 0) for f in self.frames]; peak=max(sizes+[1]); w=self.width()/len(sizes)
        for i,s in enumerate(sizes):
            h=int((self.height()-10)*s/peak); c={'I':'#ef7777','P':'#60a5fa','B':'#54cf98'}.get(self.frames[i].get('pict_type'),'#888888'); p.fillRect(int(i*w),self.height()-h,max(1,int(w)-1),h,QColor(c))
        p.setPen(QColor('white')); p.drawLine(int(self.index*w),0,int(self.index*w),self.height())
    def mousePressEvent(self,e):
        if self.frames:self.selected.emit(min(len(self.frames)-1,max(0,int(e.position().x()*len(self.frames)/self.width()))))

class Window(QMainWindow):
    def __init__(self):
        super().__init__(); self.setWindowTitle('CodecLab 4.0 | Unified Multi-codec Analyzer'); self.resize(1450,850); self.result=None; self.job=None; self.pix=None; self.cache=OrderedDict(); self.raw_cache=RawCache(); self.jobs=[]; self.pending=None; self.cancel_event=None; self.plane="Color"; self.settings=QSettings("CodecLab","CodecLab"); self.prefs=normalized({k:self.settings.value("prefs/"+k,v) for k,v in DEFAULTS.items()}); self.auto_pending=False; self.recent=[]
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        bar=QHBoxLayout(); layout.addLayout(bar)
        for title,fn in [('Open video',self.open),('Raw video',self.open_raw),('Export JSON',self.export),('Deep Analysis',self.deep),('Cancel HM',self.cancel_hm)]:
            b=QPushButton(title); b.clicked.connect(fn); bar.addWidget(b)
        menu=self.menuBar().addMenu('File'); menu.addAction('Save session',self.save_project); menu.addAction('Open session',self.open_project); menu.addAction('Relocate session',lambda:self.open_project(True)); menu.addAction('Select HM decoder',self.choose_hm); self.hm_exe=None; self.recent_menu=menu.addMenu('Recent bitstreams'); menu.addAction('Settings',self.edit_settings); analysis_menu=self.menuBar().addMenu('Analysis'); analysis_menu.addAction('CABAC Inspector',self.cabac_inspector)
        analysis_menu.addAction('Frame verification report',self.verification)
        analysis_menu.addAction('Decoder block records',self.block_report)
        analysis_menu.addAction('Feature coverage',self.coverage_report)
        analysis_menu.addAction('Batch regression…',self.batch_report)
        analysis_menu.addAction('Compare current picture with raw/video…',self.compare_current)
        help_menu=self.menuBar().addMenu('Help')
        help_menu.addAction('Codec Knowledge Base', self.knowledge)
        help_menu.addAction('Explain selected syntax', self.explain_selected)
        bar.addStretch()
        self.info=QLabel('Open AVC, HEVC, AV1 or VP9')
        self.info.setWordWrap(True)
        layout.addWidget(self.info)
        split=QSplitter(); layout.addWidget(split,1)
        self.tree=QTreeWidget(); self.tree.setHeaderLabels(['Bitstream structure','Size / type']); self.tree.itemClicked.connect(self.inspect); self.tree_dock=QDockWidget("Bitstream",self); self.tree_dock.setObjectName("bitstreamDock"); self.tree_dock.setWidget(self.tree); self.tree.setMinimumWidth(190); self.addDockWidget(Qt.DockWidgetArea.LeftDockWidgetArea,self.tree_dock)
        self.tree.header().setStretchLastSection(False)
        self.tree.header().setSectionResizeMode(0, QHeaderView.ResizeMode.Stretch)
        self.tree.header().resizeSection(1, 75)
        center=QWidget(); cl=QVBoxLayout(center); split.addWidget(center)
        controls=QHBoxLayout(); cl.addLayout(controls)
        self.mode=QComboBox(); self.mode.addItems(list(MODES)); self.mode.setCurrentText('CU'); controls.addWidget(self.mode)
        self.opacity=QSlider(Qt.Orientation.Horizontal); self.opacity.setRange(0,100); self.opacity.setValue(40); controls.addWidget(QLabel('Opacity')); controls.addWidget(self.opacity)
        self.component=QComboBox(); self.component.addItems(['Color','Y','Cb','Cr']); self.component.currentTextChanged.connect(self.change_plane); controls.addWidget(self.component)
        self.labels=QCheckBox('Labels'); controls.addWidget(self.labels)
        self.image=FrameViewer(); cl.addWidget(self.image,1); self.image.selected.connect(self.block_selected); self.image.pixel_clicked.connect(self.pixel_position)
        self.legend_text = QLabel()
        self.legend_text.setWordWrap(True)
        cl.addWidget(self.legend_text)
        self.mode.currentTextChanged.connect(self.overlay_settings); self.opacity.valueChanged.connect(self.overlay_settings); self.labels.toggled.connect(self.overlay_settings)
        tools = QHBoxLayout()
        cl.addLayout(tools)
        for title,fn in [('Fit',self.image.reset),('Save PNG',self.save_overlay),('Stats',self.block_stats),('Reference',self.reference_view),('Pixel',self.inspect_pixel)]:
            b=QPushButton(title); b.clicked.connect(fn); tools.addWidget(b)
        tools.addStretch()
        self.blockinfo=QLabel('Click CU | wheel zoom | right/middle drag pan'); self.blockinfo.setWordWrap(True); cl.addWidget(self.blockinfo)
        nav=QHBoxLayout(); cl.addLayout(nav)
        for title,delta in [('Previous',-1),('Next',1)]:
            b=QPushButton(title); b.clicked.connect(lambda checked=False,d=delta:self.goto(self.spin.value()+d)); nav.addWidget(b)
        self.spin=QSpinBox(); self.spin.setRange(0,0); self.spin.valueChanged.connect(self.load_frame); nav.addWidget(self.spin); self.frameinfo=QLabel(); nav.addWidget(self.frameinfo,1)
        self.block_button=QPushButton('Inspect CTU / CU'); self.block_button.clicked.connect(self.blocks); cl.addWidget(self.block_button)
        self.graph=Graph(); self.graph.selected.connect(self.goto); cl.addWidget(QLabel('Frame packet size | I red · P blue · B green')); cl.addWidget(self.graph)
        right=QWidget(); rl=QVBoxLayout(right); self.syntax_dock=QDockWidget("Syntax / Hex",self); self.syntax_dock.setObjectName("syntaxDock"); self.syntax_dock.setWidget(right); self.addDockWidget(Qt.DockWidgetArea.RightDockWidgetArea,self.syntax_dock); view=self.menuBar().addMenu("View"); view.addAction(self.tree_dock.toggleViewAction()); view.addAction(self.syntax_dock.toggleViewAction())
        self.search=QLineEdit(); self.search.setPlaceholderText('Search all header syntax…'); self.search.textChanged.connect(self.filter); rl.addWidget(self.search)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(['Syntax','Value','Trace bit','Bits']); self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch); rl.addWidget(self.table,2)
        self.table.cellDoubleClicked.connect(lambda *_: self.explain_selected())
        self.hex=QPlainTextEdit(); self.hex.setReadOnly(True); rl.addWidget(QLabel('NAL hex / frame metadata')); rl.addWidget(self.hex,1); self.resizeDocks([self.tree_dock,self.syntax_dock],[280,420],Qt.Orientation.Horizontal); self.statusBar().showMessage('Ready')
        self.progress=QProgressBar(); self.progress.setRange(0,0); self.progress.setFixedWidth(130); self.progress.hide(); self.statusBar().addPermanentWidget(self.progress)
        self.shortcuts=[]
        for key,fn in [('Ctrl+O',self.open),('Ctrl+S',self.save_project),('Ctrl+Left',lambda:self.goto(self.spin.value()-1)),('Ctrl+Right',lambda:self.goto(self.spin.value()+1))]:
            shortcut=QShortcut(QKeySequence(key),self); shortcut.activated.connect(fn); self.shortcuts.append(shortcut)
        self.apply_settings()
        self.update_legend()
        if self.prefs['restore_layout']:
            g=self.settings.value('window/geometry'); st=self.settings.value('window/state')
            if isinstance(g,QByteArray):self.restoreGeometry(g)
            if isinstance(st,QByteArray):self.restoreState(st,1)
        recent=self.settings.value('recent',[])
        self.recent=[str(p) for p in (recent if isinstance(recent,list) else [recent]) if p][:10] if self.prefs['remember_recent'] else []
        self.update_recent()
    def apply_settings(self):
        theme=self.prefs['theme']; app=QApplication.instance()
        app.setStyleSheet(DARK if theme=='Dark' else (LIGHT if theme=='Light' else ''))
        self.raw_cache.limit=self.prefs['raw_cache_mib']*1024*1024; self.raw_cache.clear(); self.cache.clear()
        self.mode.setCurrentText(self.prefs['default_overlay'])
    def edit_settings(self):
        if self.job is not None:return self.statusBar().showMessage('Settings unavailable during analysis')
        d=SettingsDialog(self,self.prefs)
        if d.exec():
            self.prefs=normalized(d.values())
            for k,v in self.prefs.items():self.settings.setValue('prefs/'+k,v)
            self.apply_settings()
            if not self.prefs['remember_recent']:self.recent=[]; self.settings.remove('recent')
            self.update_recent()
    def update_recent(self):
        self.recent_menu.clear()
        for path in self.recent:self.recent_menu.addAction(path,lambda checked=False,p=path:self.open_path(p))
        self.recent_menu.setEnabled(bool(self.recent))
    def open_path(self,path):
        if self.job is not None:return
        if not Path(path).is_file():return self.error('File not found: '+path)
        self.start(analyze,(path,),self.opened)
    def opened(self,r):
        self.populate(r)
        if self.prefs['remember_recent']:
            self.recent=([r['path']]+[p for p in self.recent if p!=r['path']])[:10]; self.settings.setValue('recent',self.recent); self.update_recent()
        self.auto_pending=self.prefs['auto_analysis'] and r.get('hm_eligible',False)
    def start(self,fn,args,callback):
        if self.job is not None: return
        self.job=Job(fn,*args); self.jobs.append(self.job); self.job.done.connect(callback); self.job.failed.connect(self.error); self.job.finished.connect(self.job_finished); self.job.start(); self.progress.show(); self.statusBar().showMessage('Processing…')
    def job_finished(self):
        job=self.sender(); self.jobs.remove(job); job.deleteLater();
        if self.job is job:self.job=None; self.cancel_event=None; self.progress.hide()
        if self.pending is not None and self.job is None:
            i=self.pending; self.pending=None; self.load_frame(i)
        if self.auto_pending and self.job is None:
            self.auto_pending=False; QTimer.singleShot(0,self.deep)
    def error(self,s): self.statusBar().showMessage('Error'); QMessageBox.warning(self,'CodecLab',s)
    def open(self):
        if self.job is not None:return
        path,_=QFileDialog.getOpenFileName(self,'Open video','','Video (*.264 *.h264 *.avc *.265 *.h265 *.hevc *.ivf *.obu *.vp9 *.av1 *.mp4 *.mkv *.webm *.ts *.mov);;All files (*)')
        if path:self.open_path(path)
    def populate(self,r):
        self.result=r; self.last_pixel=None; self.cache.clear(); self.raw_cache.clear(); self.graph.index=0; self.rows([]); self.hex.clear(); self.pending=None; self.tree.clear(); self.pix=None; self.image.clear(); self.image.reset(); s=r['stream']
        self.image.codec = s.get('codec_name')
        self.info.setText(f"{Path(r['path']).name} | {SUPPORTED.get(self.image.codec, self.image.codec)} | {s.get('width')}×{s.get('height')} | {s.get('profile')} | {s.get('pix_fmt')}")
        items = [('NAL units','nals')] if r['nals'] else []
        items.extend([('Header trace','headers'),('Decoded frames (display order)','frames')])
        for label,key in items:
            parent=QTreeWidgetItem(self.tree,[label,str(len(r[key]))]);
            for i,v in enumerate(r[key]):
                name=v.get('name',f"Frame {i} — {v.get('pict_type','?')} | POC {v.get('poc','?')}"); item=QTreeWidgetItem(parent,[f'{i}: {name}',str(v.get('size',v.get('pkt_size','')))]); item.setData(0,Qt.ItemDataRole.UserRole,(key,i))
        self.tree.topLevelItem(0).setExpanded(True); self.graph.frames=r['frames']; self.graph.update(); self.spin.blockSignals(True); self.spin.setRange(0,max(0,len(r['frames'])-1)); self.spin.setValue(0); self.spin.blockSignals(False); self.statusBar().showMessage('Analysis complete | '+ '; '.join(r.get('warnings',[]))); self.pending=0 if r['frames'] else None
        self.update_legend()
    def initial_frame(self):
        if self.result and self.result['frames']:self.load_frame(0)
    def goto(self,i): self.spin.setValue(max(0,min(self.spin.maximum(),i)))
    def load_frame(self,i):
        if not self.result or not self.result['frames']:return
        self.image.clear(); self.pix=None; self.last_pixel=None
        self.update_legend()
        if self.job is not None:
            self.pending=i; return
        f=self.result['frames'][i]; self.graph.index=i; self.graph.update(); self.frameinfo.setText(f"{f.get('pict_type')} | POC {f.get('poc','?')} | D {f.get('decode_index','?')} / P {i}")
        key=(i,self.plane)
        if key in self.cache:
            self.cache.move_to_end(key); self.show_frame(self.cache[key]); return
        self.requested_index=key; self.start(frame,(self.result['path'],i,self.plane),self.receive_frame)
    def receive_frame(self,data): self.cache_frame(self.requested_index,data)
    def cache_frame(self,i,data):
        self.cache[i]=data; self.cache.move_to_end(i)
        while len(self.cache)>32 or sum(map(len,self.cache.values()))>self.prefs['rgb_cache_mib']*1024*1024: self.cache.popitem(last=False)
        if (self.spin.value(),self.plane)==i:self.show_frame(data)
    def show_frame(self,data):
        self.pix=QPixmap(); self.pix.loadFromData(data)
        if self.plane in ('Cb','Cr') and not self.pix.isNull():
            f=self.result['frames'][self.spin.value()]; self.pix=self.pix.scaled(int(f.get('width',self.result['stream']['width'])),int(f.get('height',self.result['stream']['height'])),Qt.AspectRatioMode.IgnoreAspectRatio,Qt.TransformationMode.FastTransformation)
        self.statusBar().showMessage('Ready'); self.refresh()
        if self.image.mode in ('Slice','Tile','WPP') and not self.image.topology:self.statusBar().showMessage('CTU topology unavailable for this picture')
    def refresh(self):
        if not self.pix or self.pix.isNull():return
        i=self.spin.value(); rows=self.result.get('hm_blocks',{}).get(str(i),[]); crop=(0,0)
        if rows:
            try:
                x,y,w,h=geometry(self.result,i)
                if (w,h)!=(self.pix.width(),self.pix.height()):raise ValueError('SPS crop / decoded image size mismatch')
                crop=(x,y)
            except (ValueError,KeyError,IndexError) as e:
                rows=[]; self.statusBar().showMessage('Overlay disabled: '+str(e))
        self.image.topology=[]
        try:
            x,y,w,h=geometry(self.result,i)
            if (w,h)==(self.pix.width(),self.pix.height()):
                crop=(x,y); self.image.topology=topology(self.result,i)
        except (ValueError,KeyError,IndexError,TypeError):pass
        self.last_pixel=None
        self.image.cabac=ctu_overlay((self.result.get('cabac') or {}).get('frames',{}).get(str(i)),rows)
        record = self.result.get('decoder_blocks', {}).get(str(i), {})
        self.image.decoder_blocks = []
        self.image.decoder_motion = []
        if record.get('coded_width', self.pix.width()) == self.pix.width():
            self.image.decoder_blocks = record.get('blocks', [])
            self.image.decoder_motion = [dict(v, kind=int(v['source_direction'] > 0))
                                         for v in record.get('motion_vectors', [])]
            if self.image.codec == 'av1':
                self.image.decoder_motion = [
                    dict(x=b['x'], y=b['y'], w=b['w'], h=b['h'], kind=k,
                         ref=b[f'ref{k}'], motion_x=b[f'mvx{k}'], motion_y=b[f'mvy{k}'],
                         motion_scale=8)
                    for b in self.image.decoder_blocks for k in (0,1) if b[f'ref{k}'] > 0
                ]
        self.image.set_frame(self.pix,rows,crop)
        self.update_legend()
        self.chroma_status()
    def pixel_position(self,xy):
        self.last_pixel=(self.spin.value(),*xy) if xy is not None else None
    def inspect_pixel(self):
        if not self.result or self.job is not None or not getattr(self,'last_pixel',None):return self.statusBar().showMessage('Click a visible pixel first')
        i,x,y=self.last_pixel
        if i!=self.spin.value() or not self.pix:return
        self.start(native_pixel,(self.result,i,x,y,self.raw_cache),self.show_pixel)
    def show_pixel(self,data):
        text='\n'.join(f'{k}: {v}'+(f' (0x{v:X})' if k in ('Y','Cb','Cr','R','G','B','A') else '') for k,v in data.items())
        QMessageBox.information(self,'Native decoded sample',text)
    def overlay_settings(self,*args):
        self.image.mode=self.mode.currentText(); self.image.selection=None; self.block_selected(None); self.image.opacity=self.opacity.value()/100; self.image.labels=self.labels.isChecked(); self.image.update()
        self.update_legend()
        if self.image.mode in ('Slice','Tile','WPP') and not self.image.topology:self.statusBar().showMessage('CTU topology unavailable for this picture')
        self.chroma_status()
    def chroma_status(self):
        if self.image.mode.startswith('CABAC ') and not self.image.cabac:self.statusBar().showMessage('CABAC unavailable: run analysis with V2.1-patched HM')
        if self.image.mode in ('TU Cb','TU Cr') and not any(r.get('chroma_tu') for r in self.image.rows):self.statusBar().showMessage('No chroma TU records for this picture (old decoder, unsupported format or no residual tree)')
    def block_selected(self,r):
        self.blockinfo.setText('Click CU | wheel zoom | right/middle drag pan' if r is None else ' | '.join(f'{k}: {v}' for k,v in r.items() if k not in ('pu','tu','chroma_tu')))
    def save_overlay(self):
        if not self.image.pix:return
        path,_=QFileDialog.getSaveFileName(self,'Save overlay','overlay.png','PNG (*.png)')
        if path and not self.image.export(path):self.error('PNG save failed')
    def block_stats(self):
        if not self.image.rows:return
        d=QDialog(self); d.setWindowTitle('Frame block statistics'); d.resize(700,600); l=QVBoxLayout(d); tabs=QTabWidget(); l.addWidget(tabs); data=advanced_statistics(self.image.rows); t=QPlainTextEdit(json.dumps(data,indent=2)); t.setReadOnly(True); tabs.addTab(t,'Summary')
        for name,values in data.items():
            if isinstance(values,dict):tabs.addTab(Histogram(values),name)
        d.exec()

    def update_legend(self):
        summary, colors = legend(self.image)
        swatches = ' · '.join(f'<span style="color:{color}">■</span> {label}' for color,label in colors)
        self.legend_text.setText(' · '.join(part for part in (swatches, summary) if part))

    def text_report(self, title, data):
        dialog = QDialog(self)
        dialog.setWindowTitle(title)
        dialog.resize(880, 650)
        layout = QVBoxLayout(dialog)
        text = QPlainTextEdit()
        text.setReadOnly(True)
        text.setPlainText(json.dumps(data, ensure_ascii=False, indent=2))
        layout.addWidget(text)
        save = QPushButton('Save JSON…')
        def export_report():
            path, _ = QFileDialog.getSaveFileName(dialog, 'Export report', 'report.json', 'JSON (*.json)')
            if path:
                try:
                    Path(path).write_text(text.toPlainText()+'\n', encoding='utf-8')
                except OSError as error:
                    self.error(str(error))
        save.clicked.connect(export_report)
        layout.addWidget(save)
        dialog.exec()

    def verification(self):
        if self.result and self.result['frames']:
            self.text_report('Frame verification', frame_report(self.result,self.spin.value()))

    def block_report(self):
        if not self.result:
            return
        record = self.result.get('decoder_blocks', {}).get(str(self.spin.value()))
        if record:
            self.text_report('Decoder block records', record)
        else:
            self.blocks()

    def coverage_report(self):
        if self.result:
            self.text_report('Observed feature coverage', coverage(self.result))

    def batch_report(self):
        if self.job is not None:
            return
        manifest,_ = QFileDialog.getOpenFileName(self,'Open regression manifest','','JSON (*.json)')
        if manifest:
            self.start(batch,(manifest,),lambda data:self.text_report('Batch regression',data))

    def open_raw(self):
        RawDialog(self).exec()

    def compare_current(self):
        if self.result and self.result['frames'] and self.job is None:
            self.start(decode_native,(self.result,self.spin.value(),self.raw_cache),
                       lambda data: RawDialog(self, data).exec())

    def explain_selected(self):
        row = self.table.currentRow()
        if row < 0:
            return self.statusBar().showMessage('Select a syntax row first')
        name = self.table.item(row,0).text()
        en, vi = explain(name)
        QMessageBox.information(self,'Explain Syntax',f'{name}\n\nEnglish\n{en}\n\nTiếng Việt\n{vi}')

    def knowledge(self):
        dialog = QDialog(self)
        dialog.setWindowTitle('Offline Codec Knowledge Base')
        dialog.resize(910, 740)
        layout = QVBoxLayout(dialog)
        tabs = QTabWidget()
        layout.addWidget(tabs)
        for title, name in (('Tiếng Việt','KNOWLEDGE_BASE_VI.md'),('English','KNOWLEDGE_BASE_EN.md'),
                            ('User Guide','USER_GUIDE.md'),('Support','FEATURE_SUPPORT.md')):
            browser = QTextBrowser()
            browser.setOpenLinks(False)
            browser.setMarkdown((ROOT/'docs'/name).read_text(encoding='utf-8'))
            tabs.addTab(browser,title)
        dialog.exec()
    def rows(self,fields):
        self.table.setRowCount(len(fields))
        for i,f in enumerate(fields):
            for j,k in enumerate(['name','value','bit','bits']):
                inferred = f.get('origin') == 'trace_inferred'
                value = 'Derived' if inferred and k == 'bits' else f.get(k,'')
                item = QTableWidgetItem(str(value))
                notes = list(explain(f['name']))
                if inferred:
                    notes.append('FFmpeg inferred this value without consuming a bit.')
                item.setToolTip('\n'.join(notes))
                self.table.setItem(i,j,item)
    def filter(self,q):
        if self.result:self.rows([dict(f,name=g['name']+' / '+f['name']) for g in self.result['headers'] for f in g['fields'] if q.lower() in f['name'].lower()] if q else [])
    def inspect(self,item,col):
        ref=item.data(0,Qt.ItemDataRole.UserRole)
        if not ref:return
        key,i=ref; v=self.result[key][i]
        if key=='headers':self.rows(v['fields']); self.hex.setPlainText(v['name'])
        elif key=='nals':
            self.rows(self.result['headers'][v['header_index']]['fields'] if 'header_index' in v else [dict(name=k,value=x) for k,x in v.items()]);
            with open(self.result['path'],'rb') as f:f.seek(v['offset']); data=f.read(min(v['size'],65536))
            self.hex.setPlainText('\n'.join(f"{v['offset']+j:08X}  "+data[j:j+16].hex(' ') for j in range(0,len(data),16))+ ('\n[Truncated to 64 KiB]' if v['size']>65536 else ''))
        else:
            self.goto(i)
            groups = self.result['headers']
            if 'header_indices' in v:
                self.rows([dict(f, name=groups[j]['name']+' / '+f['name'])
                           for j in v['header_indices'] for f in groups[j]['fields']])
            else:
                self.rows([dict(f,name=f"NAL {n} / {f['name']}") for n in v.get('nal_indices',[])
                           if 'header_index' in self.result['nals'][n]
                           for f in groups[self.result['nals'][n]['header_index']]['fields']])
            self.hex.setPlainText(json.dumps(v,indent=2))
    def choose_hm(self):
        exe,_=QFileDialog.getOpenFileName(self,'Select instrumented HM decoder','','Executable (*.exe);;All files (*)')
        if exe:self.hm_exe=exe
    def deep(self):
        if not self.result or self.job is not None:return
        codec = self.result['stream'].get('codec_name')
        if codec in ('h264', 'vp9'):
            from core.decoder_side_data import inspect_blocks
            return self.start(inspect_blocks, (self.result,), self.decoder_done)
        if codec == 'av1':
            from core.av1_trace import inspect_av1
            return self.start(inspect_av1, (self.result,), self.decoder_done)
        if not self.result.get('hm_eligible', bool(self.result['nals'])):
            return self.statusBar().showMessage('HEVC deep inspection requires an Annex B elementary stream.')
        exe=self.hm_exe or tool('TAppDecoder')
        if not Path(exe).is_file():self.choose_hm(); exe=self.hm_exe
        if exe:
            self.cancel_event=threading.Event()
            self.start(decode_hm,(exe,self.result['path'],self.result['frames'],self.cancel_event,True),self.deep_done)
    def cancel_hm(self):
        if self.cancel_event is not None:self.cancel_event.set(); self.statusBar().showMessage('Cancelling HM…')
    def change_plane(self,plane):
        self.plane=plane; self.load_frame(self.spin.value())
    def save_project(self):
        if not self.result or self.job is not None:return
        p,_=QFileDialog.getSaveFileName(self,'Save session','analysis.codecproj','CodecLab (*.codecproj)')
        if p:self.start(save_session,(p,self.result,dict(index=self.spin.value(),mode=self.mode.currentText(),opacity=self.opacity.value(),labels=self.labels.isChecked(),plane=self.plane)),lambda _:self.statusBar().showMessage('Session saved'))
    def open_project(self,relocate=False):
        if self.job is not None:return
        p,_=QFileDialog.getOpenFileName(self,'Open session','','CodecLab (*.codecproj)')
        if not p:return
        source=None
        if relocate:
            source,_=QFileDialog.getOpenFileName(self,'Locate original bitstream','','HEVC (*.265 *.hevc *.h265);;All files (*)')
            if not source:return
        self.start(load_session,(p,source),self.restore_project)
    def restore_project(self,payload):
        r,settings=payload
        if r.get('kind') == 'raw':
            return self.error('Open raw sessions from Raw video.')
        self.populate(r)
        self.mode.setCurrentText(settings.get('mode','CU')); self.opacity.setValue(int(settings.get('opacity',40))); self.labels.setChecked(bool(settings.get('labels',False))); self.component.setCurrentText(settings.get('plane','Color'))
        self.goto(int(settings.get('index',0))); self.pending=self.spin.value()
    def reference_view(self):
        r=self.image.selection
        if not r or 'ref_poc_l0' not in r:return self.statusBar().showMessage('Select a PU in PU or MV mode first')
        if self.job is not None:return
        choices={}
        for l in ('l0','l1'):
            ids=reference_indices(self.result['frames'],self.spin.value(),r.get('ref_poc_'+l))
            if len(ids)==1:choices[l.upper()+' | POC '+str(r['ref_poc_'+l])]=(ids[0],l)
        if not choices:return self.statusBar().showMessage('No unique reference picture available')
        choice,ok=QInputDialog.getItem(self,'Reference picture','Reference',list(choices),0,False)
        if ok:
            i,l=choices[choice]; self.start(frame,(self.result['path'],i),lambda data:self.show_reference(data,i,r,l))
    def show_reference(self,data,i,r,l):
        pix=QPixmap(); pix.loadFromData(data)
        if pix.isNull():return self.error('Reference decode failed')
        d=QDialog(self); d.setWindowTitle(f'Reference display frame {i} | {l.upper()}'); d.resize(850,600); layout=QVBoxLayout(d); viewer=FrameViewer(); viewer.mode='None'; viewer.set_frame(pix,[],(0,0));
        try:
            cx,cy,w,h=geometry(self.result,i)
            if (w,h)==(pix.width(),pix.height()):
                viewer.crop=(cx,cy); viewer.selection=dict(x=r['x']+r['mvx_'+l]/4,y=r['y']+r['mvy_'+l]/4,w=r['w'],h=r['h'])
        except (ValueError,KeyError,IndexError,TypeError):pass
        layout.addWidget(viewer); layout.addWidget(QLabel(f"MV quarter-pel: {r.get('mvx_'+l)}, {r.get('mvy_'+l)}")); d.exec()
    def cabac_inspector(self):
        if not self.result or not self.result.get('cabac'):return self.statusBar().showMessage('Run HM Deep Analysis with V2.1 CABAC decoder first')
        CabacDialog(self,self.result['cabac'],self.result['frames'],self.spin.value()).exec()
    def deep_done(self,payload):
        data,cabac=payload
        self.result['hm_blocks']=data
        if cabac is None:self.result.pop('cabac',None)
        else:self.result['cabac']=cabac
        self.statusBar().showMessage(f'HM trace loaded: {sum(map(len,data.values()))} CUs; {sum(len(r.get("pu",[])) for rs in data.values() for r in rs)} PUs; {sum(len(r.get("tu",[])) for rs in data.values() for r in rs)} luma TUs')
        self.refresh()

    def decoder_done(self, data):
        self.result['decoder_blocks'] = data
        self.mode.setCurrentText('Decoder Quantizer')
        self.refresh()
        self.statusBar().showMessage(f'Decoder observations loaded for {len(data)} display pictures')
    def blocks(self):
        if not self.result:return
        rows=self.result.get('hm_blocks',{}).get(str(self.spin.value()),[])
        if not rows:
            self.statusBar().showMessage('Run HM Deep Analysis first');return
        dialog=QDialog(self); dialog.setWindowTitle(f'CTU / CU Inspector — display frame {self.spin.value()}'); dialog.resize(950,650)
        layout=QVBoxLayout(dialog); combo=QComboBox(); layout.addWidget(combo)
        ids=sorted({r['ctu'] for r in rows}); combo.addItems([str(x) for x in ids]); table=QTableWidget(); layout.addWidget(table)
        keys=[k for k in rows[0] if k not in ('pu','tu','chroma_tu')]; table.setColumnCount(len(keys)); table.setHorizontalHeaderLabels(keys)
        def update(index):
            selected=[r for r in rows if r['ctu']==ids[index]]; table.setRowCount(len(selected))
            for i,r in enumerate(selected):
                for j,k in enumerate(keys):table.setItem(i,j,QTableWidgetItem(str(r[k])))
        combo.currentIndexChanged.connect(update); update(0); dialog.exec()
    def export(self):
        if not self.result:return
        p,_=QFileDialog.getSaveFileName(self,'Export','analysis.json','JSON (*.json)')
        if p:Path(p).write_text(json.dumps(self.result,indent=2),encoding='utf-8')
    def closeEvent(self,e):
        if self.job is not None:e.ignore(); self.statusBar().showMessage('Wait for current operation to finish')
        else:
            if self.prefs['restore_layout']:
                self.settings.setValue('window/geometry',self.saveGeometry()); self.settings.setValue('window/state',self.saveState(1))
            else:self.settings.remove('window')
            self.settings.sync(); e.accept()

DARK = """
QWidget { background: #111722; color: #dce5f2; font-size: 13px; }
QTreeWidget, QTableWidget, QPlainTextEdit, QTextBrowser, QLineEdit, QSpinBox, QComboBox {
    background: #1b2432; border: 1px solid #344156; selection-background-color: #365b83;
}
QMenu, QTabBar::tab, QHeaderView::section { background: #243143; padding: 5px; }
QMenu::item:selected, QTabBar::tab:selected { background: #365b83; }
QPushButton { background: #29476a; padding: 7px 12px; border-radius: 4px; }
QPushButton:hover { background: #365b83; }
QPushButton:disabled { color: #8795a7; background: #253143; }
QSplitter::handle { background: #344156; }
"""
LIGHT = """
QWidget { background: #f4f6fa; color: #152238; font-size: 13px; }
QTreeWidget, QTableWidget, QPlainTextEdit, QTextBrowser, QLineEdit, QSpinBox, QComboBox {
    background: #ffffff; border: 1px solid #c5d1e1; selection-background-color: #c9e2fb;
    selection-color: #152238;
}
QMenu, QTabBar::tab, QHeaderView::section { background: #e5ebf4; padding: 5px; }
QMenu::item:selected, QTabBar::tab:selected { background: #c9e2fb; }
QPushButton { background: #e0e9f4; padding: 7px 12px; border-radius: 4px; }
QPushButton:hover { background: #c9e2fb; }
QPushButton:disabled { color: #627388; background: #e8edf5; }
"""
if __name__=='__main__':
    if len(sys.argv) == 4 and sys.argv[1] == '--batch':
        reports = batch(sys.argv[2])
        Path(sys.argv[3]).write_text(json.dumps(reports, ensure_ascii=False, indent=2)+'\n',
                                    encoding='utf-8')
        sys.exit(1 if any(item['status'] in ('FAIL','ERROR') for item in reports) else 0)
    app=QApplication(sys.argv); app.setStyle('Fusion'); w=Window(); w.show()
    if len(sys.argv) == 3 and sys.argv[1] == '--smoke':
        def smoke():
            try:
                import av
                w.knowledge_check = all((ROOT/'docs'/name).is_file() for name in (
                    'KNOWLEDGE_BASE_VI.md','KNOWLEDGE_BASE_EN.md','USER_GUIDE.md','FEATURE_SUPPORT.md'))
                from core.engine import run
                binaries = {name: run(name, ['-version']).stdout.decode(errors='replace').splitlines()[0]
                            for name in ('ffmpeg','ffprobe')}
                binaries.update({name: Path(tool(name)).is_file() for name in ('TAppDecoder','CodecLabAv1')})
                if not w.knowledge_check or not all(binaries.values()):
                    raise RuntimeError('Missing bundled docs or tools')
                report = dict(title=w.windowTitle(), knowledge=w.knowledge_check, tools=binaries, av=av.__version__)
                status = 0
            except Exception as error:
                report, status = {'error': str(error)}, 1
            Path(sys.argv[2]).write_text(json.dumps(report,indent=2),encoding='utf-8')
            app.exit(status)
        QTimer.singleShot(0, smoke)
    sys.exit(app.exec())

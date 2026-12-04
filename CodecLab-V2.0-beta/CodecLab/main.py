import sys,json
from collections import OrderedDict
from pathlib import Path
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtGui import QPixmap,QPainter,QColor
from PySide6.QtWidgets import *
from core.engine import analyze,frame
from core.hm_engine import decode_hm
from core.block_statistics import geometry, statistics
from ui.frame_viewer import FrameViewer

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
        super().__init__(); self.setWindowTitle('CodecLab 2.0-beta | HEVC Analyzer'); self.resize(1450,850); self.result=None; self.job=None; self.pix=None; self.cache=OrderedDict(); self.jobs=[]; self.pending=None
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        bar=QHBoxLayout(); layout.addLayout(bar)
        for title,fn in [('Open bitstream',self.open),('Export JSON',self.export),('HM Deep Analysis',self.deep)]:
            b=QPushButton(title); b.clicked.connect(fn); bar.addWidget(b)
        self.info=QLabel('Open an Annex B HEVC file'); bar.addWidget(self.info,1)
        split=QSplitter(); layout.addWidget(split,1)
        self.tree=QTreeWidget(); self.tree.setHeaderLabels(['Bitstream structure','Size / type']); self.tree.itemClicked.connect(self.inspect); split.addWidget(self.tree)
        center=QWidget(); cl=QVBoxLayout(center); split.addWidget(center)
        controls=QHBoxLayout(); cl.addLayout(controls)
        self.mode=QComboBox(); self.mode.addItems(['None','CTU','CU','QP','Pred','Skip','PU','TU','MV L0','MV L1','Intra']); self.mode.setCurrentText('CU'); controls.addWidget(self.mode)
        self.opacity=QSlider(Qt.Orientation.Horizontal); self.opacity.setRange(0,100); self.opacity.setValue(40); controls.addWidget(QLabel('Opacity')); controls.addWidget(self.opacity)
        self.labels=QCheckBox('Labels'); controls.addWidget(self.labels)
        self.image=FrameViewer(); cl.addWidget(self.image,1); self.image.selected.connect(self.block_selected)
        self.mode.currentTextChanged.connect(self.overlay_settings); self.opacity.valueChanged.connect(self.overlay_settings); self.labels.toggled.connect(self.overlay_settings)
        for title,fn in [('Fit',self.image.reset),('Save PNG',self.save_overlay),('Stats',self.block_stats)]:
            b=QPushButton(title); b.clicked.connect(fn); controls.addWidget(b)
        self.blockinfo=QLabel('Click CU | wheel zoom | right/middle drag pan'); self.blockinfo.setWordWrap(True); cl.addWidget(self.blockinfo)
        nav=QHBoxLayout(); cl.addLayout(nav)
        for title,delta in [('Previous',-1),('Next',1)]:
            b=QPushButton(title); b.clicked.connect(lambda checked=False,d=delta:self.goto(self.spin.value()+d)); nav.addWidget(b)
        self.spin=QSpinBox(); self.spin.setRange(0,0); self.spin.valueChanged.connect(self.load_frame); nav.addWidget(self.spin); self.frameinfo=QLabel(); nav.addWidget(self.frameinfo,1)
        self.block_button=QPushButton('Inspect CTU / CU'); self.block_button.clicked.connect(self.blocks); cl.addWidget(self.block_button)
        self.graph=Graph(); self.graph.selected.connect(self.goto); cl.addWidget(QLabel('Frame packet size | I red · P blue · B green')); cl.addWidget(self.graph)
        right=QWidget(); rl=QVBoxLayout(right); split.addWidget(right)
        self.search=QLineEdit(); self.search.setPlaceholderText('Search all header syntax…'); self.search.textChanged.connect(self.filter); rl.addWidget(self.search)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(['Syntax','Value','NAL/RBSP bit','Bits']); self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch); rl.addWidget(self.table,2)
        self.hex=QPlainTextEdit(); self.hex.setReadOnly(True); rl.addWidget(QLabel('NAL hex / frame metadata')); rl.addWidget(self.hex,1); split.setSizes([310,650,490]); self.statusBar().showMessage('Ready')
    def start(self,fn,args,callback):
        if self.job is not None: return
        self.job=Job(fn,*args); self.jobs.append(self.job); self.job.done.connect(callback); self.job.failed.connect(self.error); self.job.finished.connect(self.job_finished); self.job.start(); self.statusBar().showMessage('Processing…')
    def job_finished(self):
        job=self.sender(); self.jobs.remove(job); job.deleteLater();
        if self.job is job:self.job=None
        if self.pending is not None and self.job is None:
            i=self.pending; self.pending=None; self.load_frame(i)
    def error(self,s): self.statusBar().showMessage('Error'); QMessageBox.warning(self,'CodecLab',s)
    def open(self):
        if self.job is not None:return
        path,_=QFileDialog.getOpenFileName(self,'Open HEVC','','HEVC (*.265 *.h265 *.hevc);;All files (*)')
        if path:self.start(analyze,(path,),self.populate)
    def populate(self,r):
        self.result=r; self.cache.clear(); self.pending=None; self.tree.clear(); self.pix=None; self.image.clear(); self.image.reset(); s=r['stream']; self.info.setText(f"{Path(r['path']).name} | {s.get('width')}×{s.get('height')} | {s.get('profile')} | {s.get('pix_fmt')}")
        for label,key in [('NAL units','nals'),('Header trace','headers'),('Decoded frames (display order)','frames')]:
            parent=QTreeWidgetItem(self.tree,[label,str(len(r[key]))]);
            for i,v in enumerate(r[key]):
                name=v.get('name',f"Frame {i} — {v.get('pict_type','?')} | POC {v.get('poc','?')}"); item=QTreeWidgetItem(parent,[f'{i}: {name}',str(v.get('size',v.get('pkt_size','')))]); item.setData(0,Qt.ItemDataRole.UserRole,(key,i))
        self.tree.topLevelItem(0).setExpanded(True); self.graph.frames=r['frames']; self.graph.update(); self.spin.blockSignals(True); self.spin.setRange(0,max(0,len(r['frames'])-1)); self.spin.setValue(0); self.spin.blockSignals(False); self.statusBar().showMessage('Analysis complete | '+ '; '.join(r.get('warnings',[]))); self.pending=0 if r['frames'] else None
    def initial_frame(self):
        if self.result and self.result['frames']:self.load_frame(0)
    def goto(self,i): self.spin.setValue(max(0,min(self.spin.maximum(),i)))
    def load_frame(self,i):
        if not self.result or not self.result['frames']:return
        self.image.clear(); self.pix=None
        if self.job is not None:
            self.pending=i; return
        f=self.result['frames'][i]; self.graph.index=i; self.graph.update(); self.frameinfo.setText(f"{f.get('pict_type')} | POC {f.get('poc','?')} | D {f.get('decode_index','?')} / P {i}")
        if i in self.cache:
            self.cache.move_to_end(i); self.show_frame(self.cache[i]); return
        self.requested_index=i; self.start(frame,(self.result['path'],i),self.receive_frame)
    def receive_frame(self,data): self.cache_frame(self.requested_index,data)
    def cache_frame(self,i,data):
        self.cache[i]=data; self.cache.move_to_end(i)
        while len(self.cache)>32 or sum(map(len,self.cache.values()))>128*1024*1024: self.cache.popitem(last=False)
        if self.spin.value()==i:self.show_frame(data)
    def show_frame(self,data):
        self.pix=QPixmap(); self.pix.loadFromData(data); self.statusBar().showMessage('Ready'); self.refresh()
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
        self.image.set_frame(self.pix,rows,crop)
    def overlay_settings(self,*args):
        self.image.mode=self.mode.currentText(); self.image.selection=None; self.block_selected(None); self.image.opacity=self.opacity.value()/100; self.image.labels=self.labels.isChecked(); self.image.update()
    def block_selected(self,r):
        self.blockinfo.setText('Click CU | wheel zoom | right/middle drag pan' if r is None else ' | '.join(f'{k}: {v}' for k,v in r.items() if k not in ('pu','tu')))
    def save_overlay(self):
        if not self.image.pix:return
        path,_=QFileDialog.getSaveFileName(self,'Save overlay','overlay.png','PNG (*.png)')
        if path and not self.image.export(path):self.error('PNG save failed')
    def block_stats(self):
        if not self.image.rows:return
        d=QDialog(self); d.setWindowTitle('Frame block statistics'); d.resize(600,500); l=QVBoxLayout(d); t=QPlainTextEdit(json.dumps(statistics(self.image.rows),indent=2)); t.setReadOnly(True); l.addWidget(t); d.exec()
    def rows(self,fields):
        self.table.setRowCount(len(fields))
        for i,f in enumerate(fields):
            for j,k in enumerate(['name','value','bit','bits']):self.table.setItem(i,j,QTableWidgetItem(str(f.get(k,''))))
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
            self.goto(i); self.rows([dict(f,name=f"NAL {n} / {f['name']}") for n in v.get('nal_indices',[]) if 'header_index' in self.result['nals'][n] for f in self.result['headers'][self.result['nals'][n]['header_index']]['fields']]); self.hex.setPlainText(json.dumps(v,indent=2))
    def deep(self):
        if not self.result or self.job is not None:return
        exe,_=QFileDialog.getOpenFileName(self,'Select instrumented HM decoder','','Executable (*.exe);;All files (*)')
        if exe:self.start(decode_hm,(exe,self.result['path'],self.result['frames']),self.deep_done)
    def deep_done(self,data):
        self.result['hm_blocks']=data
        self.statusBar().showMessage(f'HM trace loaded: {sum(map(len,data.values()))} CUs; {sum(len(r.get("pu",[])) for rs in data.values() for r in rs)} PUs; {sum(len(r.get("tu",[])) for rs in data.values() for r in rs)} luma TUs')
        self.refresh()
    def blocks(self):
        if not self.result:return
        rows=self.result.get('hm_blocks',{}).get(str(self.spin.value()),[])
        if not rows:
            self.statusBar().showMessage('Run HM Deep Analysis first');return
        dialog=QDialog(self); dialog.setWindowTitle(f'CTU / CU Inspector — display frame {self.spin.value()}'); dialog.resize(950,650)
        layout=QVBoxLayout(dialog); combo=QComboBox(); layout.addWidget(combo)
        ids=sorted({r['ctu'] for r in rows}); combo.addItems([str(x) for x in ids]); table=QTableWidget(); layout.addWidget(table)
        keys=[k for k in rows[0] if k not in ('pu','tu')]; table.setColumnCount(len(keys)); table.setHorizontalHeaderLabels(keys)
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
        else:e.accept()

if __name__=='__main__':
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet('QWidget {background:#111722;color:#dce5f2;font-size:12px;} QTreeWidget,QTableWidget,QPlainTextEdit,QLineEdit,QSpinBox {background:#1b2432;border:1px solid #344156;} QPushButton {background:#29476a;padding:7px;border-radius:4px;} QHeaderView::section {background:#273548;padding:5px;} QSplitter::handle {background:#344156;}'); w=Window(); w.show(); sys.exit(app.exec())

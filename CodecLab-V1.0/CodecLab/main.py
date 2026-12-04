import sys,json
from pathlib import Path
from PySide6.QtCore import Qt,QThread,Signal
from PySide6.QtGui import QPixmap,QPainter,QColor
from PySide6.QtWidgets import *
from core.engine import analyze,frame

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
        super().__init__(); self.setWindowTitle('CodecLab 1.0 | HEVC Analyzer'); self.resize(1450,850); self.result=None; self.job=None; self.pix=None
        root=QWidget(); self.setCentralWidget(root); layout=QVBoxLayout(root)
        bar=QHBoxLayout(); layout.addLayout(bar)
        for title,fn in [('Open bitstream',self.open),('Export JSON',self.export)]:
            b=QPushButton(title); b.clicked.connect(fn); bar.addWidget(b)
        self.info=QLabel('Open an Annex B HEVC file'); bar.addWidget(self.info,1)
        split=QSplitter(); layout.addWidget(split,1)
        self.tree=QTreeWidget(); self.tree.setHeaderLabels(['Bitstream structure','Size / type']); self.tree.itemClicked.connect(self.inspect); split.addWidget(self.tree)
        center=QWidget(); cl=QVBoxLayout(center); split.addWidget(center)
        self.image=QLabel('No frame loaded'); self.image.setAlignment(Qt.AlignmentFlag.AlignCenter); self.image.setMinimumSize(320,200); self.image.setSizePolicy(QSizePolicy.Policy.Ignored,QSizePolicy.Policy.Ignored); cl.addWidget(self.image,1)
        nav=QHBoxLayout(); cl.addLayout(nav)
        for title,delta in [('Previous',-1),('Next',1)]:
            b=QPushButton(title); b.clicked.connect(lambda checked=False,d=delta:self.goto(self.spin.value()+d)); nav.addWidget(b)
        self.spin=QSpinBox(); self.spin.setRange(0,0); self.spin.valueChanged.connect(self.load_frame); nav.addWidget(self.spin); self.frameinfo=QLabel(); nav.addWidget(self.frameinfo,1)
        self.graph=Graph(); self.graph.selected.connect(self.goto); cl.addWidget(QLabel('Frame packet size | I red · P blue · B green')); cl.addWidget(self.graph)
        right=QWidget(); rl=QVBoxLayout(right); split.addWidget(right)
        self.search=QLineEdit(); self.search.setPlaceholderText('Search all header syntax…'); self.search.textChanged.connect(self.filter); rl.addWidget(self.search)
        self.table=QTableWidget(0,4); self.table.setHorizontalHeaderLabels(['Syntax','Value','RBSP bit','Bits']); self.table.horizontalHeader().setSectionResizeMode(0,QHeaderView.ResizeMode.Stretch); rl.addWidget(self.table,2)
        self.hex=QPlainTextEdit(); self.hex.setReadOnly(True); rl.addWidget(QLabel('NAL hex / frame metadata')); rl.addWidget(self.hex,1); split.setSizes([310,650,490]); self.statusBar().showMessage('Ready')
    def start(self,fn,args,callback):
        if self.job and self.job.isRunning(): return
        self.job=Job(fn,*args); self.job.done.connect(callback); self.job.failed.connect(self.error); self.job.start(); self.statusBar().showMessage('Processing…')
    def error(self,s): self.statusBar().showMessage('Error'); QMessageBox.warning(self,'CodecLab',s)
    def open(self):
        if self.job and self.job.isRunning():return
        path,_=QFileDialog.getOpenFileName(self,'Open HEVC','','HEVC (*.265 *.h265 *.hevc);;All files (*)')
        if path:self.start(analyze,(path,),self.populate)
    def populate(self,r):
        self.result=r; self.tree.clear(); self.pix=None; self.image.clear(); s=r['stream']; self.info.setText(f"{Path(r['path']).name} | {s.get('width')}×{s.get('height')} | {s.get('profile')} | {s.get('pix_fmt')}")
        for label,key in [('NAL units','nals'),('Header trace','headers'),('Decoded frames (display order)','frames')]:
            parent=QTreeWidgetItem(self.tree,[label,str(len(r[key]))]);
            for i,v in enumerate(r[key]):
                name=v.get('name',f"Frame {i} — {v.get('pict_type','?')}"); item=QTreeWidgetItem(parent,[f'{i}: {name}',str(v.get('size',v.get('pkt_size','')))]); item.setData(0,Qt.ItemDataRole.UserRole,(key,i))
        self.tree.topLevelItem(0).setExpanded(True); self.graph.frames=r['frames']; self.graph.update(); self.spin.blockSignals(True); self.spin.setRange(0,max(0,len(r['frames'])-1)); self.spin.setValue(0); self.spin.blockSignals(False); self.statusBar().showMessage('Analysis complete'); self.job.finished.connect(self.initial_frame) if self.job.isRunning() else self.initial_frame()
    def initial_frame(self):
        if self.result and self.result['frames']:self.load_frame(0)
    def goto(self,i): self.spin.setValue(max(0,min(self.spin.maximum(),i)))
    def load_frame(self,i):
        if not self.result or not self.result['frames']:return
        if self.job and self.job.isRunning():return
        f=self.result['frames'][i]; self.graph.index=i; self.graph.update(); self.frameinfo.setText(f"{f.get('pict_type')} | {f.get('pkt_size','?')} bytes"); self.start(frame,(self.result['path'],i),self.show_frame)
    def show_frame(self,data):
        self.pix=QPixmap(); self.pix.loadFromData(data); self.refresh(); self.statusBar().showMessage('Ready')
        if self.graph.index!=self.spin.value(): self.job.finished.connect(lambda:self.load_frame(self.spin.value())) if self.job.isRunning() else self.load_frame(self.spin.value())
    def refresh(self):
        if self.pix and not self.pix.isNull():self.image.setPixmap(self.pix.scaled(self.image.size(),Qt.AspectRatioMode.KeepAspectRatio,Qt.TransformationMode.SmoothTransformation))
    def resizeEvent(self,e): super().resizeEvent(e); self.refresh()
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
            self.rows([dict(name=k,value=x) for k,x in v.items()]);
            with open(self.result['path'],'rb') as f:f.seek(v['offset']); data=f.read(min(v['size'],65536))
            self.hex.setPlainText('\n'.join(f"{v['offset']+j:08X}  "+data[j:j+16].hex(' ') for j in range(0,len(data),16))+ ('\n[Truncated to 64 KiB]' if v['size']>65536 else ''))
        else:self.goto(i); self.rows([]); self.hex.setPlainText(json.dumps(v,indent=2))
    def export(self):
        if not self.result:return
        p,_=QFileDialog.getSaveFileName(self,'Export','analysis.json','JSON (*.json)')
        if p:Path(p).write_text(json.dumps(self.result,indent=2),encoding='utf-8')
    def closeEvent(self,e):
        if self.job and self.job.isRunning():e.ignore(); self.statusBar().showMessage('Wait for current operation to finish')
        else:e.accept()

if __name__=='__main__':
    app=QApplication(sys.argv); app.setStyle('Fusion'); app.setStyleSheet('QWidget {background:#111722;color:#dce5f2;font-size:12px;} QTreeWidget,QTableWidget,QPlainTextEdit,QLineEdit,QSpinBox {background:#1b2432;border:1px solid #344156;} QPushButton {background:#29476a;padding:7px;border-radius:4px;} QHeaderView::section {background:#273548;padding:5px;} QSplitter::handle {background:#344156;}'); w=Window(); w.show(); sys.exit(app.exec())

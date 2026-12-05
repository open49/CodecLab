from PySide6.QtWidgets import (QDialog,QVBoxLayout,QHBoxLayout,QLabel,QComboBox,QTableWidget,QTableWidgetItem,QPushButton,QFileDialog,QMessageBox,QTabWidget,QPlainTextEdit,QHeaderView)
from PySide6.QtCore import Qt
from core.cabac import FIELDS,total,export_csv
from ui.histogram import Histogram
import json

class CabacDialog(QDialog):
    def __init__(self,parent,data,frames,index):
        super().__init__(parent);self.data=data;self.frames=frames;self.setWindowTitle('CABAC Inspector — logical bins');self.resize(1100,650)
        l=QVBoxLayout(self);bar=QHBoxLayout();l.addLayout(bar);self.scope=QComboBox();self.scope.addItems(['Stream']+[f'Display {i} | POC {f.get("poc")}' for i,f in enumerate(frames)]);bar.addWidget(self.scope,1)
        b=QPushButton('Export CTU CSV');b.clicked.connect(self.save);bar.addWidget(b)
        l.addWidget(QLabel('Aligned bypass is a subset of bypass. PCM raw bits are excluded from total bins. Counts are not HW cycles.'))
        self.summary=QLabel();self.summary.setWordWrap(True);l.addWidget(self.summary);self.tabs=QTabWidget();l.addWidget(self.tabs,1)
        self.scope.currentIndexChanged.connect(self.refresh);self.scope.setCurrentIndex(index+1);self.refresh()
    def table(self,headers,rows):
        t=QTableWidget(len(rows),len(headers));t.setHorizontalHeaderLabels(headers);t.setSortingEnabled(False)
        for i,row in enumerate(rows):
            for j,v in enumerate(row):
                item=QTableWidgetItem();item.setData(Qt.ItemDataRole.DisplayRole,v);t.setItem(i,j,item)
        t.setSortingEnabled(True);t.horizontalHeader().setSectionResizeMode(QHeaderView.ResizeMode.ResizeToContents);return t
    def refresh(self,*_):
        while self.tabs.count():w=self.tabs.widget(0);self.tabs.removeTab(0);w.deleteLater()
        k=self.scope.currentIndex()-1;data=self.data
        if k<0:
            v=data['stream_counts'];extra=data['outside_slice'];rows=[[int(i),p['poc'],total(p['counts']),*[p['counts'][f] for f in FIELDS]] for i,p in data['frames'].items()];self.tabs.addTab(self.table(['Display','POC','Total',*FIELDS],rows),'Pictures');label='Outside slice'
        else:
            p=data['frames'][str(k)];v=p['counts'];extra=p['outside_ctu'];label='Outside CTU (within slice)'
            rows=[[int(i),total(r),*[r[f] for f in FIELDS]] for i,r in p['ctus'].items()];self.tabs.addTab(self.table(['CTU RS','Total',*FIELDS],rows),'CTUs')
            segrows=[[s['index'],len(s['ctu_addresses']),s['ctu_addresses'][0],total(s['counts']),total(s['outside_ctu']),*[s['counts'][f] for f in FIELDS]] for s in p['segments']];self.tabs.addTab(self.table(['Segment','CTUs','First RS','Total','Outside CTU',*FIELDS],segrows),'Slice segments')
        self.summary.setText(f'Total bins: {total(v):,} | Regular: {v["regular"]:,} | Bypass: {v["bypass"]:,} | Termination: {v["termination"]:,} | {label}: {total(extra):,}')
        self.tabs.addTab(Histogram({f:v[f] for f in FIELDS[:3]}),'Bin mix');t=QPlainTextEdit(json.dumps(dict(counts=v,unassigned=extra),indent=2));t.setReadOnly(True);self.tabs.addTab(t,'Details')
    def save(self):
        p,_=QFileDialog.getSaveFileName(self,'Export CABAC CTU counts','cabac_ctu.csv','CSV (*.csv)')
        if p:
            try:export_csv(p,self.data,self.frames)
            except (OSError,ValueError) as e:QMessageBox.critical(self,'Export failed',str(e))

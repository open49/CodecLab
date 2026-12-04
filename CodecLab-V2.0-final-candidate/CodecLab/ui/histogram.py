from PySide6.QtWidgets import QWidget
from PySide6.QtGui import QPainter,QColor
class Histogram(QWidget):
    def __init__(self,values):
        super().__init__(); self.values=list(values.items()); self.setMinimumHeight(130)
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#161e2b'))
        if not self.values:return
        peak=max(v for k,v in self.values) or 1; w=self.width()/len(self.values)
        for i,(k,v) in enumerate(self.values):
            h=int((self.height()-38)*v/peak); x=int(i*w); y=self.height()-20-h
            p.fillRect(x+2,y,max(1,int(w)-4),h,QColor('#60a5fa')); p.setPen(QColor('white'))
            if w>=25:p.drawText(x+2,y-3,str(v));p.drawText(x+2,self.height()-4,str(k))

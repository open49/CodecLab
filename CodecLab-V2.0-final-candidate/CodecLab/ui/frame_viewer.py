import math
from PySide6.QtCore import Qt,QRectF,QPointF,Signal
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap
from PySide6.QtWidgets import QWidget
from core.block_statistics import hit
from core.intra import intra_vector
from core.spatial_index import SpatialIndex

class FrameViewer(QWidget):
    selected=Signal(object)
    pixel_clicked=Signal(object)
    def __init__(self):
        super().__init__(); self.setMinimumSize(320,200); self.pix=None; self.rows=[]; self.mode='CU'; self.opacity=.4; self.zoom=1.; self.pan=QPointF(); self.drag=None; self.crop=(0,0); self.selection=None; self.labels=False; self.topology=[]; self.index=SpatialIndex()
    def clear(self):
        self.pix=None; self.rows=[]; self.topology=[]; self.index=SpatialIndex(); self.selection=None; self.selected.emit(None); self.update()
    def set_frame(self,pix,rows,crop):
        self.pix=pix; self.rows=rows; self.index=SpatialIndex(rows); self.crop=crop; self.selection=None; self.selected.emit(None); self.update()
    def reset(self): self.zoom=1.; self.pan=QPointF(); self.update()
    def scale(self):
        return min(self.width()/self.pix.width(),self.height()/self.pix.height())*self.zoom if self.pix and not self.pix.isNull() else 1.
    def origin(self):
        s=self.scale(); return QPointF((self.width()-self.pix.width()*s)/2,(self.height()-self.pix.height()*s)/2)+self.pan
    def paintEvent(self,event):
        p=QPainter(self); p.fillRect(self.rect(),QColor('#101620')); self.draw(p)
    def draw(self,p,native=False):
        if not self.pix or self.pix.isNull():
            p.setPen(QColor('#aab8ca')); p.drawText(self.rect(),Qt.AlignmentFlag.AlignCenter,'No frame loaded'); return
        p.save()
        if not native:
            p.translate(self.origin()); p.scale(self.scale(),self.scale())
        p.setClipRect(QRectF(0,0,self.pix.width(),self.pix.height())); p.drawPixmap(0,0,self.pix)
        p.translate(-self.crop[0],-self.crop[1]); pen=QPen(QColor('#78f0b4')); pen.setCosmetic(True); p.setPen(pen)
        seen=set()
        if self.mode in ('Slice','Tile','WPP'):
            key={'Slice':'segment','Tile':'tile','WPP':'wpp_row'}[self.mode]
            for r in self.topology:
                v=r[key]
                if v is None:continue
                rect=QRectF(r['x'],r['y'],r['w'],r['h']); color=QColor.fromHsv((v*137)%360,180,230); color.setAlphaF(self.opacity); p.fillRect(rect,color); p.drawRect(rect)
                if self.labels:p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(v))
        elif self.mode in ('TU Cb','TU Cr'):
            comp=self.mode[3:]
            for cu in self.rows:
                for r in cu.get('chroma_tu',[]):
                    if r['component']!=comp:continue
                    rect=QRectF(r['x'],r['y'],r['w'],r['h']); color=QColor('#60a5fa' if comp=='Cb' else '#f87171'); color.setAlphaF(self.opacity if r['cbf'] else self.opacity*.25); p.fillRect(rect,color); p.drawRect(rect)
                    if self.labels:p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(r['cbf']))
        elif self.mode in ('PU','TU','MV L0','MV L1','Intra','Intra Arrow'):
            for cu in self.rows:
                for r in cu.get('tu' if self.mode=='TU' else 'pu',[]):
                    rect=QRectF(r['x'],r['y'],r['w'],r['h']); p.drawRect(rect)
                    if self.mode.startswith('MV'):
                        l=self.mode[-2:].lower(); dx=r.get('mvx_'+l); dy=r.get('mvy_'+l)
                        if dx is None or dy is None:continue
                        a=rect.center(); b=a+QPointF(dx/4,dy/4)
                        p.save(); arrow=QPen(QColor('#60a5fa' if l=='l0' else '#f87171'),1.5); arrow.setCosmetic(True); p.setPen(arrow); p.drawLine(a,b)
                        if dx or dy:
                            angle=math.atan2(dy,dx); length=min(4,math.hypot(dx,dy)/4)
                            for offset in (-.55,.55):p.drawLine(b,b-QPointF(length*math.cos(angle+offset),length*math.sin(angle+offset)))
                        else:p.drawEllipse(a,1,1)
                        p.restore()
                    elif self.mode=='Intra Arrow':
                        mode=r.get('intra_luma'); vector=intra_vector(mode)
                        if vector:
                            a=rect.center(); dx,dy=vector; length=min(rect.width(),rect.height())*.36; b=a+QPointF(dx*length,dy*length); p.drawLine(a,b)
                            angle=math.atan2(dy,dx)
                            for offset in (-.55,.55):p.drawLine(b,b-QPointF(length*.35*math.cos(angle+offset),length*.35*math.sin(angle+offset)))
                        elif mode in (0,1):p.drawText(rect,Qt.AlignmentFlag.AlignCenter,'Planar' if mode==0 else 'DC')
                    elif self.mode=='Intra' or self.labels:
                        v=r.get('intra_luma') if self.mode=='Intra' else (r.get('transform_depth') if self.mode=='TU' else r.get('pu_index'))
                        if v is not None:
                            label={0:'Planar',1:'DC'}.get(v,str(v)) if self.mode=='Intra' else str(v)
                            p.save(); font=p.font(); font.setPixelSize(8); p.setFont(font); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,label); p.restore()
        elif self.mode!='None':
            for r in self.rows:
                if self.mode=='CTU':
                    if r['ctu'] in seen: continue
                    seen.add(r['ctu']); rect=QRectF(r['ctu_x'],r['ctu_y'],r['ctu_w'],r['ctu_h']); label=str(r['ctu'])
                else:
                    rect=QRectF(r['x'],r['y'],r['w'],r['h']); label=f"{r['w']}x{r['h']}"
                    color=None
                    if self.mode=='QP':
                        color=QColor.fromHsvF((1-max(0,min(1,(r['qp']+12)/63)))*.66, .9, .95); label=str(r['qp'])
                    elif self.mode=='Pred':
                        label='SKIP' if r['skip'] else r['prediction']; color=QColor({'SKIP':'#eab308','INTRA':'#ef4444','INTER':'#3b82f6'}[label])
                    elif self.mode=='Skip':
                        label=str(r['skip']); color=QColor('#eab308' if r['skip'] else '#334155')
                    if color: color.setAlphaF(self.opacity); p.fillRect(rect,color)
                p.drawRect(rect)
                if self.labels and rect.width()>=16:
                    p.save(); p.setPen(QColor('white')); font=p.font(); font.setPixelSize(8); p.setFont(font); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,label); p.restore()
        if self.selection:
            r=self.selection; pen=QPen(QColor('#ffffff'),2); pen.setCosmetic(True); p.setPen(pen); p.drawRect(QRectF(r['x'],r['y'],r['w'],r['h']))
        p.restore()
    def wheelEvent(self,e):
        if not self.pix: return
        pt=e.position(); old=self.scale(); local=(pt-self.origin())/old; self.zoom=max(.25,min(16,self.zoom*1.2**(e.angleDelta().y()/120))); self.pan+=pt-self.origin()-local*self.scale(); self.update(); e.accept()
    def mousePressEvent(self,e):
        if not self.pix:return
        if e.button() in (Qt.MouseButton.RightButton,Qt.MouseButton.MiddleButton): self.drag=e.position(); return
        if e.button()==Qt.MouseButton.LeftButton:
            pt=(e.position()-self.origin())/self.scale(); self.selection=self.index.hit(pt.x()+self.crop[0],pt.y()+self.crop[1]) if 0<=pt.x()<self.pix.width() and 0<=pt.y()<self.pix.height() else None; 
            if self.selection and self.mode in ('TU Cb','TU Cr'):
                self.selection=hit([r for r in self.selection.get('chroma_tu',[]) if r['component']==self.mode[3:]],pt.x()+self.crop[0],pt.y()+self.crop[1])
            if self.selection and self.mode in ('PU','TU','MV L0','MV L1','Intra','Intra Arrow'):
                kind='tu' if self.mode=='TU' else 'pu'; child=hit(self.selection.get(kind,[]),pt.x()+self.crop[0],pt.y()+self.crop[1]); self.selection=child or self.selection
            if 0<=pt.x()<self.pix.width() and 0<=pt.y()<self.pix.height():
                self.pixel_clicked.emit((int(pt.x()),int(pt.y())))
                if self.mode in ('Slice','Tile','WPP'):self.selection=hit(self.topology,pt.x()+self.crop[0],pt.y()+self.crop[1])
            else:self.pixel_clicked.emit(None)
            self.selected.emit(self.selection); self.update()
    def mouseMoveEvent(self,e):
        if self.drag is not None: self.pan+=e.position()-self.drag; self.drag=e.position(); self.update()
    def mouseReleaseEvent(self,e): self.drag=None
    def export(self,path):
        if not self.pix:return False
        out=QPixmap(self.pix.size()); out.fill(QColor('black')); p=QPainter(out); self.draw(p,True); p.end(); return out.save(path,'PNG')

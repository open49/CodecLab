import math
from PySide6.QtCore import Qt,QRectF,QPointF,Signal
from PySide6.QtGui import QPainter,QColor,QPen,QPixmap
from PySide6.QtWidgets import QWidget
from core.block_statistics import hit
from core.intra import intra_vector
from core.spatial_index import SpatialIndex
from ui.overlay_legend import CABAC, CHROMA, MOTION, OUTLINE, PREDICTION, SELECTED, SKIP, TOPOLOGY, cabac_ceiling, heat, topology_color

class FrameViewer(QWidget):
    selected=Signal(object)
    pixel_clicked=Signal(object)
    def __init__(self):
        super().__init__(); self.setMinimumSize(320,200); self.pix=None; self.rows=[]; self.mode='CU'; self.opacity=.4; self.zoom=1.; self.pan=QPointF(); self.drag=None; self.crop=(0,0); self.selection=None; self.labels=False; self.topology=[]; self.cabac=[]; self.index=SpatialIndex()
        self.decoder_blocks = []
        self.decoder_motion = []
        self.codec = None
    def clear(self):
        self.pix=None; self.rows=[]; self.topology=[]; self.cabac=[]; self.index=SpatialIndex(); self.selection=None; self.selected.emit(None); self.update()
        self.decoder_blocks = []
        self.decoder_motion = []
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
        p.translate(-self.crop[0],-self.crop[1]); pen=QPen(QColor(OUTLINE)); pen.setCosmetic(True); p.setPen(pen)
        seen=set()
        if self.mode in ('Decoder Blocks', 'Decoder Quantizer', 'Decoder Motion'):
            self.draw_decoder(p)
        elif self.mode.startswith('CABAC '):
            key=CABAC[self.mode]
            peak=cabac_ceiling(self.cabac,key) or 1
            for r in self.cabac:
                rect=QRectF(r['x'],r['y'],r['w'],r['h']); color=heat(r[key]/peak,.85); color.setAlphaF(self.opacity); p.fillRect(rect,color); p.drawRect(rect)
                if self.labels:p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(r[key]))
        elif self.mode in ('Slice','Tile','WPP'):
            key=TOPOLOGY[self.mode]
            for r in self.topology:
                v=r[key]
                if v is None:continue
                rect=QRectF(r['x'],r['y'],r['w'],r['h']); color=topology_color(v); color.setAlphaF(self.opacity); p.fillRect(rect,color); p.drawRect(rect)
                if self.labels:p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(v))
        elif self.mode in ('TU Cb','TU Cr'):
            comp=self.mode[3:]
            for cu in self.rows:
                for r in cu.get('chroma_tu',[]):
                    if r['component']!=comp:continue
                    rect=QRectF(r['x'],r['y'],r['w'],r['h']); color=QColor(CHROMA[comp]); color.setAlphaF(self.opacity if r['cbf'] else self.opacity*.25); p.fillRect(rect,color); p.drawRect(rect)
                    if self.labels:p.drawText(rect,Qt.AlignmentFlag.AlignCenter,str(r['cbf']))
        elif self.mode in ('PU','TU','MV L0','MV L1','Intra','Intra Arrow'):
            for cu in self.rows:
                for r in cu.get('tu' if self.mode=='TU' else 'pu',[]):
                    rect=QRectF(r['x'],r['y'],r['w'],r['h']); p.drawRect(rect)
                    if self.mode.startswith('MV'):
                        l=self.mode[-2:].lower(); dx=r.get('mvx_'+l); dy=r.get('mvy_'+l)
                        if dx is None or dy is None:continue
                        a=rect.center(); b=a+QPointF(dx/4,dy/4)
                        p.save(); arrow=QPen(QColor(MOTION[l]),1.5); arrow.setCosmetic(True); p.setPen(arrow); p.drawLine(a,b)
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
                        color=heat((r['qp']+12)/63,.9); label=str(r['qp'])
                    elif self.mode=='Pred':
                        label='SKIP' if r['skip'] else r['prediction']; color=QColor(PREDICTION[label])
                    elif self.mode=='Skip':
                        label=str(r['skip']); color=QColor(SKIP[r['skip']])
                    if color: color.setAlphaF(self.opacity); p.fillRect(rect,color)
                p.drawRect(rect)
                if self.labels and rect.width()>=16:
                    p.save(); p.setPen(QColor('white')); font=p.font(); font.setPixelSize(8); p.setFont(font); p.drawText(rect,Qt.AlignmentFlag.AlignCenter,label); p.restore()
        if self.selection:
            r=self.selection; pen=QPen(QColor(SELECTED),2); pen.setCosmetic(True); p.setPen(pen); p.drawRect(QRectF(r['x'],r['y'],r['w'],r['h']))
        p.restore()

    def draw_decoder(self, painter):
        if self.mode == 'Decoder Motion':
            for vector in self.decoder_motion:
                rect = QRectF(vector['x'], vector['y'], vector['w'], vector['h'])
                scale = vector['motion_scale']
                a = rect.center()
                b = a + QPointF(vector['motion_x'] / scale, vector['motion_y'] / scale)
                color = MOTION['l0' if vector['kind'] == 0 else 'l1']
                pen = QPen(QColor(color), 1.5)
                pen.setCosmetic(True)
                painter.setPen(pen)
                painter.drawLine(a, b)
                painter.drawEllipse(b, 1, 1)
            return
        low, high = (-36, 51) if self.codec == 'h264' else (0, 255)
        for block in self.decoder_blocks:
            rect = QRectF(block['x'], block['y'], block['w'], block['h'])
            if self.mode == 'Decoder Quantizer':
                color = heat((block['quantizer'] - low) / (high - low), .9)
                color.setAlphaF(self.opacity)
                painter.fillRect(rect, color)
            painter.drawRect(rect)
            if self.labels:
                label = str(block['quantizer']) if self.mode == 'Decoder Quantizer' else f"{block['w']}×{block['h']}"
                painter.drawText(rect, Qt.AlignmentFlag.AlignCenter, label)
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
                if self.mode.startswith('CABAC '):self.selection=hit(self.cabac,pt.x()+self.crop[0],pt.y()+self.crop[1])
                if self.mode in ('Decoder Blocks', 'Decoder Quantizer'):
                    self.selection = hit(self.decoder_blocks,pt.x(),pt.y())
                if self.mode == 'Decoder Motion':
                    self.selection = hit(self.decoder_motion,pt.x(),pt.y())
            else:self.pixel_clicked.emit(None)
            self.selected.emit(self.selection); self.update()
    def mouseMoveEvent(self,e):
        if self.drag is not None: self.pan+=e.position()-self.drag; self.drag=e.position(); self.update()
    def mouseReleaseEvent(self,e): self.drag=None
    def export(self,path):
        if not self.pix:return False
        out=QPixmap(self.pix.size()); out.fill(QColor('black')); p=QPainter(out); self.draw(p,True); p.end(); return out.save(path,'PNG')

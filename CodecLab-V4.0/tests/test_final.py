import tempfile, unittest, threading, sys, struct
from pathlib import Path
from core.session import fingerprint, save_session, load_session
from core.final_stats import advanced_statistics, reference_indices
from core.engine import run,frame
class FinalTests(unittest.TestCase):
    def test_session(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'a.265'; p.write_bytes(b'original'); q=Path(t)/'a.codecproj'
            r=dict(path=str(p),source_sha256=fingerprint(p),stream={},frames=[],headers=[],nals=[],hm_blocks={'0':[]})
            save_session(q,r,{'index':0}); loaded,settings=load_session(q)
            self.assertEqual(loaded,r); self.assertEqual(settings,{'index':0})
            moved=p.with_name('b.265'); p.rename(moved); self.assertEqual(load_session(q,moved)[0]['path'],str(moved))
            moved.write_bytes(b'changed'); self.assertRaises(ValueError,load_session,q,moved)
    def test_stats(self):
        r=dict(ctu=0,qp=22,w=16,h=16,skip=0,prediction='INTRA',pu=[dict(w=16,h=16)],tu=[dict(w=8,h=8)]*4)
        self.assertEqual(advanced_statistics([r])['TU size histogram'],{'8x8':4})
        self.assertEqual(reference_indices([{'poc':0},{'poc':2}],1,0),[0])
    def test_planes(self):
        with tempfile.TemporaryDirectory() as t:
            for fmt in ('yuv420p','yuv420p10le'):
                p=Path(t)/(fmt+'.265'); run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=64x48:rate=1','-frames:v','1','-pix_fmt',fmt,'-c:v','libx265','-threads','2','-x265-params','pools=1:frame-threads=1','-f','hevc',p])
                for plane,size in [('Color',(64,48)),('Y',(64,48)),('Cb',(32,24)),('Cr',(32,24))]:
                    data=frame(p,0,plane); self.assertEqual(data[:4],b'\x89PNG'); self.assertEqual(struct.unpack('>II',data[16:24]),size)

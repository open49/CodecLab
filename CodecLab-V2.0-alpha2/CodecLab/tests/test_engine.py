import sys, tempfile, unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from core.engine import analyze, frame, run
class BackendTest(unittest.TestCase):
    def test_streams(self):
        with tempfile.TemporaryDirectory() as tmp:
            for depth,slices in [(8,1),(10,2)]:
                with self.subTest(depth=depth):
                    path=Path(tmp)/f'test{depth}.hevc'
                    run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=256x192:rate=5','-frames:v','8','-pix_fmt','yuv420p' if depth==8 else 'yuv420p10le','-c:v','libx265','-threads','2','-x265-params',f'pools=2:frame-threads=1:slices={slices}:bframes=3','-f','hevc',path])
                    r=analyze(path)
                    self.assertEqual(r['warnings'],[])
                    self.assertEqual([f['poc'] for f in r['frames']],list(range(8)))
                    self.assertTrue(all('header_index' in n for n in r['nals']))
                    self.assertTrue(all(len(f['slices'])==slices for f in r['frames']))
                    self.assertNotEqual([f['decode_index'] for f in r['frames']],list(range(8)))
                    self.assertTrue(frame(path,7).startswith(b'\x89PNG'))
if __name__=='__main__': unittest.main()

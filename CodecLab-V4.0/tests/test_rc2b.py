import unittest,tempfile
from pathlib import Path
from core.raw_cache import RawCache
from core.intra import intra_vector
from core.picture_identity import identities,map_marked
from core.hm_engine import parse_trace
from core.final_stats import reference_indices
from core.engine import analyze,run
from hm.patch_hm_rc2 import patch
CU='CLCU,0,0,0,0,64,64,0,0,32,32,22,INTER,0,1\n'
class RC2bTests(unittest.TestCase):
    def test_cache(self):
        c=RawCache(4); self.assertEqual(c.get(1,lambda:b'12'),b'12'); self.assertEqual(c.get(1,lambda:self.fail('cache miss')),b'12'); c.get(2,lambda:b'345'); self.assertNotIn(1,c.items); c.get(3,lambda:b'12345'); self.assertNotIn(3,c.items); c.clear(); self.assertEqual(c.size,0)
    def test_angles(self):
        self.assertEqual(intra_vector(10),(-1,0)); self.assertEqual(intra_vector(26),(0,-1)); self.assertIsNone(intra_vector(0)); self.assertIsNone(intra_vector(1)); self.assertLess(intra_vector(18)[0],0); self.assertGreater(intra_vector(34)[0],0)
        for m in range(2,35):self.assertAlmostEqual(sum(v*v for v in intra_vector(m)),1)
    def test_markers(self):
        pics=parse_trace(['CLPIC,0,0\n',CU,'CLPIC,1,0\n',CU],True); self.assertEqual(len(pics),2)
        frames=[dict(poc=0,decode_index=2),dict(poc=0,decode_index=0)]
        self.assertEqual(len(map_marked(pics,frames)),2)
        with self.assertRaises(ValueError):parse_trace(['CLPIC,0,1\n',CU],True)
        with self.assertRaises(ValueError):map_marked(pics,[dict(poc=1,decode_index=0),frames[0]])
        with self.assertRaises(ValueError):parse_trace([CU,CU])
    def test_patch(self):
        with tempfile.TemporaryDirectory() as t:
            p=Path(t)/'source/Lib/TLibDecoder/TDecCu.cpp';p.parent.mkdir(parents=True); orig='// CODECLAB_BETA_V1\n  std::printf("CLCU,example");';p.write_text(orig); self.assertTrue(patch(t));self.assertFalse(patch(t));self.assertEqual(p.with_suffix('.cpp.beta').read_text(),orig);self.assertIn('CLPIC',p.read_text())
    def test_real_concat(self):
        with tempfile.TemporaryDirectory() as t:
            a=Path(t)/'a.265'; p=Path(t)/'concat.265'
            run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=128x128:rate=3','-frames:v','4','-c:v','libx265','-threads','2','-x265-params','pools=1:frame-threads=1:bframes=2:repeat-headers=1','-f','hevc',a]);p.write_bytes(a.read_bytes()*2);r=analyze(p); f=r['frames'];self.assertEqual(len(f),8);self.assertEqual({x['sequence_id'] for x in f},{0,1});self.assertEqual(sum(x['poc']==0 for x in f),2)
            i=next(i for i,x in enumerate(f) if x['sequence_id']==1 and x['poc']==1); refs=reference_indices(f,i,0);self.assertEqual(len(refs),1);self.assertEqual(f[refs[0]]['sequence_id'],1)

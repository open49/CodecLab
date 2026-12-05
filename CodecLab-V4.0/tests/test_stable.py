import random,re,tempfile,unittest
from pathlib import Path
from core.hm_engine import parse_trace
from core.chroma_analysis import KEYS
from core.spatial_index import SpatialIndex
from core.block_statistics import hit
from core.settings import normalized
from core.final_stats import advanced_statistics
from hm.patch_hm_final import patch,HELPER
CU='CLCU,0,0,0,0,64,64,0,0,8,8,22,INTRA,0,3\n'
CB='CLTUC,0,0,0,0,1,0,0,4,4,1,0,-1,36\n'
CR='CLTUC,0,0,0,0,2,0,0,4,4,1,1,0,36\n'
class StableTests(unittest.TestCase):
    def test_chroma(self):
        r=parse_trace(['CLPIC,0,0\n',CU,CB,CR],True)[0][0]; cb,cr=r['chroma_tu']; self.assertEqual((cb['w'],cb['sample_w'],cb['component']),(8,4,'Cb')); self.assertIsNone(cb['transform_skip']); self.assertEqual(cr['transform_skip'],0); self.assertEqual(cr['intra_chroma_hm'],36); self.assertEqual(advanced_statistics([r])['Cb TU size histogram'],{'4x4':1})
    def test_bad_chroma(self):
        for lines in ([CB],[CU,CB,CB],[CU,CB.replace(',1,0,0,4,4,',',1,4,0,4,4,')],[CU,CB.replace(',0,-1,36',',0,1,36')],[CU,CB.replace('CLTUC,0,','CLTUC,1,')]):
            with self.subTest(lines=lines),self.assertRaises(ValueError):parse_trace(lines)
    def test_index(self):
        rows=[dict(x=x,y=y,w=8,h=8) for y in range(0,128,8) for x in range(0,128,8)]; rows.insert(0,dict(x=60,y=60,w=16,h=16)); idx=SpatialIndex(rows); rng=random.Random(7)
        for _ in range(2000):
            x,y=rng.uniform(-5,140),rng.uniform(-5,140); self.assertIs(idx.hit(x,y),hit(rows,x,y))
    def test_settings(self):
        v=normalized(dict(theme='System',raw_cache_mib='256',rgb_cache_mib=-5,remember_recent='false',auto_analysis='true',default_overlay='TU Cb')); self.assertEqual(v['raw_cache_mib'],256); self.assertEqual(v['rgb_cache_mib'],128); self.assertFalse(v['remember_recent']); self.assertTrue(v['auto_analysis']); self.assertEqual(v['default_overlay'],'TU Cb')
    def test_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'source/Lib/TLibDecoder/TDecCu.cpp';p.parent.mkdir(parents=True); s='Void\nTDecCu::xDecompressCU( TComDataCU* pCtu, UInt uiAbsPartIdx, UInt uiDepth )\n{\n// CODECLAB_LEAF_V1\n// CODECLAB_BETA_V1\n// CODECLAB_PICTURE_V1\n  m_ppcCU[uiDepth]->copySubCU( pCtu, uiAbsPartIdx );\n}';p.write_text(s); self.assertTrue(patch(tmp)); self.assertFalse(patch(tmp)); self.assertEqual(p.with_suffix('.cpp.rc2b').read_text(),s); out=p.read_text();self.assertLess(out.index('static void clTraceChroma'),out.index('TDecCu::xDecompressCU')); self.assertEqual(out.count('CLTUC,'),1)
            p.write_text(s.replace('copySubCU','bad')); with_error=False
            try:patch(tmp)
            except ValueError:with_error=True
            self.assertTrue(with_error);self.assertIn('bad',p.read_text())
    def test_protocol(self):
        fmt=re.search(r'printf\("CLTUC,([^\"]+)',HELPER).group(1); self.assertEqual(len(re.findall(r'%[du]',fmt)),len(KEYS))

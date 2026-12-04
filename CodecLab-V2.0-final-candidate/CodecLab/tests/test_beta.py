import unittest,tempfile,re
from pathlib import Path
from core.hm_engine import parse_trace,PU_KEYS,TU_KEYS
from hm.patch_hm_beta import patch,HOOK
CU='CLCU,0,0,0,0,64,64,0,0,32,32,22,INTER,0,1\n'
PU='CLPU,0,0,0,0,0,0,0,32,32,0,1,0,-1,-1,0,24,-8,1,-1,0,0,-1,-2,0\n'
TU='CLTU,0,0,0,0,0,0,32,32,0,1,0\n'
class BetaTest(unittest.TestCase):
    def test_children(self):
        r=parse_trace([CU,PU,TU])[0][0]; self.assertEqual(r['pu'][0]['mvx_l0'],24); self.assertIsNone(r['pu'][0]['ref_l1']); self.assertEqual(r['pu'][0]['ref_poc_l0'],-2); self.assertEqual(r['tu'][0]['cbf_luma'],1)
    def test_invalid(self):
        for records in ([PU],[CU,PU,PU],[CU,TU.replace(',32,32,',',64,32,')],[CU,PU.replace('CLPU,0,','CLPU,1,')]):
            with self.assertRaises(ValueError):parse_trace(records)
    def test_patch(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'source/Lib/TLibDecoder/TDecCu.cpp';p.parent.mkdir(parents=True);p.write_text('// CODECLAB_LEAF_V1\n// Residual reconstruction'); self.assertTrue(patch(tmp)); self.assertFalse(patch(tmp));self.assertTrue(p.with_suffix('.cpp.alpha1').exists())
    def test_protocol(self):
        for name,keys in [('CLPU',PU_KEYS),('CLTU',TU_KEYS)]:
            fmt=re.search(r'printf\("'+name+r',([^\"]+)',HOOK).group(1);self.assertEqual(len(re.findall(r'%[du]',fmt)),len(keys))

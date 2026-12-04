import unittest
from core.hm_engine import parse_trace
LINE='CLCU,0,0,0,0,64,64,0,0,32,32,22,INTRA,0,1\n'
class TraceTest(unittest.TestCase):
    def test_record(self):
        self.assertEqual(parse_trace([LINE])[0][0]['qp'],22)
    def test_empty(self):
        with self.assertRaises(ValueError):parse_trace(['HM banner'])
    def test_duplicate(self):
        with self.assertRaises(ValueError):parse_trace([LINE,LINE])

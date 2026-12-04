import unittest
from core.block_statistics import hit,statistics,geometry
class OverlayTest(unittest.TestCase):
    def test_hit(self):
        r=dict(x=8,y=16,w=8,h=8,ctu=0,qp=22,skip=0,prediction='INTRA')
        self.assertEqual(hit([r],8,16),r); self.assertIsNone(hit([r],16,16)); self.assertEqual(statistics([r])['QP histogram'],{22:1})
    def test_crop(self):
        s=dict(sps_seq_parameter_set_id=0,chroma_format_idc=1,pic_width_in_luma_samples=1920,pic_height_in_luma_samples=1088,conf_win_left_offset=2,conf_win_bottom_offset=4)
        p=dict(pps_pic_parameter_set_id=0,pps_seq_parameter_set_id=0)
        v=dict(slice_pic_parameter_set_id=0)
        result=dict(frames=[dict(first_slice_nal=2)],nals=[dict(type=t,header_index=i) for i,t in enumerate([33,34,19])],headers=[dict(fields=[dict(name=k,value=x) for k,x in a.items()]) for a in [s,p,v]])
        self.assertEqual(geometry(result,0),(4,0,1916,1080))

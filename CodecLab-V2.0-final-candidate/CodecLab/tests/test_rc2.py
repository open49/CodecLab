import unittest,tempfile
from pathlib import Path
from core.rc2 import topology,read_samples,pixel
from core.engine import run,analyze
class RC2Tests(unittest.TestCase):
    def test_tile_scan(self):
        sp=dict(sps_seq_parameter_set_id=0,log2_min_luma_coding_block_size_minus3=0,log2_diff_max_min_luma_coding_block_size=3,pic_width_in_luma_samples=256,pic_height_in_luma_samples=128)
        pp=dict(pps_pic_parameter_set_id=0,pps_seq_parameter_set_id=0,tiles_enabled_flag=1,num_tile_columns_minus1=1,entropy_coding_sync_enabled_flag=1)
        r=dict(nals=[dict(type=t,header_index=i) for i,t in enumerate([33,34,1])],headers=[dict(fields=[dict(name=k,value=v) for k,v in d.items()]) for d in [sp,pp,dict(slice_pic_parameter_set_id=0)]],frames=[dict(first_slice_nal=2,slices=[dict(ctu_address=0,nal_index=2),dict(ctu_address=2,nal_index=3)])])
        rows=topology(r,0); self.assertEqual([x['ctu'] for x in rows],[0,1,4,5,2,3,6,7]); self.assertEqual([x['segment'] for x in rows],[0]*4+[1]*4)
    def test_native_values(self):
        vals=[0,1,2,1023,512,768]; b=b''.join(v.to_bytes(2,'little') for v in vals)
        self.assertEqual(read_samples(b,'yuv420p10le',2,2,1,1)['Y'],1023); self.assertEqual(read_samples(b,'yuv420p10le',2,2,1,1)['Cr'],768)
        with self.assertRaises(ValueError):read_samples(b[:-1],'yuv420p10le',2,2,1,1)
    def test_real(self):
        with tempfile.TemporaryDirectory() as t:
            for fmt in ('yuv420p','yuv420p10le'):
                p=Path(t)/(fmt+'.265'); run('ffmpeg',['-v','error','-f','lavfi','-i','testsrc2=size=128x128:rate=1','-frames:v','1','-pix_fmt',fmt,'-c:v','libx265','-threads','2','-x265-params','pools=1:frame-threads=1:slices=2','-f','hevc',p]); r=analyze(p); rows=topology(r,0); self.assertEqual(sum(x['w']*x['h'] for x in rows),128*128); self.assertEqual(len({x['segment'] for x in rows}),2); self.assertEqual(pixel(r,0,10,10)['bit_depth'],10 if '10' in fmt else 8)

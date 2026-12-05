import csv, tempfile, unittest, shutil, subprocess
from pathlib import Path
from core.cabac import CabacTrace, total, counts, ctu_overlay, export_csv
from hm.patch_hm_cabac import patch

# Minimal C++ stand-ins exercise both signature branches and aligned dispatch;
# NOT HM itself and NOT a bitstream decoder.
BIN=r'''#include "TDecBinCoderCABAC.h"
#if STATS
Void TDecBinCABAC::decodeBin(UInt& ruiBin, ContextModel& rcCtxModel, int stat)
#else
Void TDecBinCABAC::decodeBin(UInt& ruiBin, ContextModel& rcCtxModel)
#endif
{
 if (ruiBin) {rcCtxModel.updateLPS();} else {rcCtxModel.updateMPS();}
}
Void TDecBinCABAC::decodeBinEP(UInt& ruiBin)
{
 if(m_uiRange==256) {decodeAlignedBinsEP(ruiBin,1);return;}
}
Void TDecBinCABAC::decodeBinsEP(UInt& ruiBin, Int numBins)
{
 if(m_uiRange==256) {decodeAlignedBinsEP(ruiBin,numBins);return;}
}
Void TDecBinCABAC::decodeAlignedBinsEP(UInt& ruiBins, Int numBins)
{
}
Void TDecBinCABAC::decodeBinTrm(UInt& ruiBin)
{
}
Void TDecBinCABAC::xReadPCMCode(UInt uiLength, UInt& ruiCode)
{
}
'''
HEADER=r'''#pragma once
using UInt=unsigned int;using Int=int;using Void=void;
struct ContextModel {void updateMPS(){} void updateLPS(){} };
struct TDecBinCABAC {unsigned m_uiRange=510;
#if STATS
 void decodeBin(UInt&,ContextModel&,int);
#else
 void decodeBin(UInt&,ContextModel&);
#endif
 void decodeBinEP(UInt&);void decodeBinsEP(UInt&,Int);void decodeAlignedBinsEP(UInt&,Int);void decodeBinTrm(UInt&);void xReadPCMCode(UInt,UInt&);
};
'''
SLICE=r'''#include "TDecBinCoderCABAC.h"
#include <cstdio>
struct SPS {bool getUseSAO(){return true;}};
struct TComPic {int getPOC(){return 0;}};
struct Ctu {int getCtuRsAddr(){return 0;}};
struct Slice {SPS s;SPS* getSPS(){return &s;}};
struct Decoder {TDecBinCABAC b;
 void decodeCtu(Ctu*,bool&) {UInt v=0;ContextModel c;
#if STATS
 b.decodeBin(v,c,0);v=1;b.decodeBin(v,c,0);
#else
 b.decodeBin(v,c);v=1;b.decodeBin(v,c);
#endif
 b.decodeBinEP(v);b.decodeBinsEP(v,4);b.m_uiRange=256;b.decodeBinEP(v);b.decodeBinsEP(v,5);b.decodeAlignedBinsEP(v,3);b.decodeBinTrm(v);b.xReadPCMCode(8,v);}
 void decompressCtu(Ctu*) {std::printf("CLPIC,0,0\n");}
};
struct TDecSlice {Decoder d;Decoder* m_pcCuDecoder=&d;void decompressSlice(TComPic* pcPic);};
Void TDecSlice::decompressSlice(TComPic* pcPic)
{
 Slice sl;Slice* pcSlice=&sl; Ctu c; Ctu* pCtu=&c;bool isLastCtuOfSliceSegment=true;UInt v=0;
 if ( pcSlice->getSPS()->getUseSAO() )
 {m_pcCuDecoder->b.decodeBinEP(v);}
 m_pcCuDecoder->decodeCtu ( pCtu, isLastCtuOfSliceSegment );
 m_pcCuDecoder->decompressCtu ( pCtu );
 m_pcCuDecoder->b.decodeBinTrm(v);
}
int main(){TComPic p; TDecSlice s;s.decompressSlice(&p);return 0;}
'''
def fixture(root):
    d=Path(root)/'source/Lib/TLibDecoder';d.mkdir(parents=True)
    for n,s in [('TDecCu.cpp','// CODECLAB_CHROMA_V1'),('TDecBinCoderCABAC.cpp',BIN),('TDecSlice.cpp',SLICE),('TDecBinCoderCABAC.h',HEADER)]: (d/n).write_text(s)
    return d

def trace():
    return ['CLPIC,0,0','CLCAB,0,0,2,15,1,9,8,1,1','CLCSL,0,-1,2,15,2,9,8,1,1','CLPIC,1,0','CLCAB,0,0,2,3,1,0,0,2,0','CLCSL,0,-1,2,3,1,0,0,2,0','CLCTOTAL,1,4,18,3,9,8,3,1']
FRAMES=[dict(poc=0,decode_index=0,sequence_id=0,slices=[dict(ctu_address=0)]),dict(poc=0,decode_index=1,sequence_id=1,slices=[dict(ctu_address=0)])]
BLOCKS={str(i):[dict(ctu=0,ctu_x=0,ctu_y=0,ctu_w=64,ctu_h=64)] for i in range(2)}
def parse(lines,frames=FRAMES,blocks=BLOCKS):
    t=CabacTrace()
    for l in lines:t.feed(l)
    return t.finish(frames,blocks)

class CabacTests(unittest.TestCase):
    def test_totals_and_reset(self):
        d=parse(trace());self.assertEqual(total(d['stream_counts']),25);self.assertEqual(total(d['frames']['0']['outside_ctu']),1);self.assertEqual(d['frames']['1']['ctus']['0']['regular'],2);self.assertEqual(total(d['outside_slice']),0);self.assertEqual(ctu_overlay(d['frames']['0'],BLOCKS['0'])[0]['total_bins'],18)
    def test_display_reorder(self):
        d=parse(trace(),list(reversed(FRAMES)));self.assertEqual(d['frames']['1']['ctus']['0']['bypass'],15)
    def test_old_decoder(self):self.assertIsNone(parse(['CLPIC,0,0','CLCU,ignored']))
    def test_invalid(self):
        lines=trace()
        for v in (lines[:-1],lines[:2]+lines[1:], [l.replace('2,15,1,9,8,1,1','2,15,1,19,8,1,1') for l in lines], [l.replace('2,15,2,9,8,1,1','2,14,2,9,8,1,1') for l in lines], [l.replace('CLCTOTAL,1,4,18','CLCTOTAL,1,4,17') for l in lines]):
            with self.subTest(v=v),self.assertRaises(ValueError):parse(v)
        with self.assertRaises(ValueError):parse(lines,blocks={'0':[dict(ctu=1)],'1':BLOCKS['1']})
    def test_csv(self):
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'a.csv';export_csv(p,parse(trace()),FRAMES)
            with p.open(encoding='utf-8-sig') as f:rows=list(csv.DictReader(f))
            self.assertEqual(len(rows),2);self.assertEqual(rows[0]['total_bins'],'18');self.assertEqual(rows[1]['sequence_id'],'1')
    def test_patch_backup(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=fixture(tmp);self.assertTrue(patch(tmp));self.assertFalse(patch(tmp));self.assertEqual((d/'TDecSlice.cpp.v20').read_text(),SLICE);self.assertEqual((d/'TDecBinCoderCABAC.cpp.v20').read_text(),BIN)
        with tempfile.TemporaryDirectory() as tmp:
            d=fixture(tmp);(d/'TDecSlice.cpp').write_text('broken');
            with self.assertRaises(ValueError):patch(tmp)
            self.assertEqual((d/'TDecBinCoderCABAC.cpp').read_text(),BIN);self.assertFalse((d/'TDecBinCoderCABAC.cpp.v20').exists())
    @unittest.skipUnless(shutil.which('g++') or shutil.which('cl'),
                         'C++ fixture requires g++ or a Visual Studio developer shell')
    def test_cpp_fixture(self):
        with tempfile.TemporaryDirectory() as tmp:
            d=fixture(tmp);patch(tmp)
            for mode in (0,1):
                exe = Path(tmp)/('demo.exe' if shutil.which('cl') else 'demo')
                sources = [str(d/'TDecBinCoderCABAC.cpp'), str(d/'TDecSlice.cpp')]
                command = (
                    ['cl', '/nologo', '/EHsc', f'/DSTATS={mode}', *sources, f'/Fe:{exe}']
                    if shutil.which('cl') else
                    ['g++', '-std=c++11', f'-DSTATS={mode}', *sources, '-o', str(exe)]
                )
                subprocess.run(command, cwd=tmp, check=True, capture_output=True)
                output=subprocess.check_output([str(exe)],text=True).splitlines();t=CabacTrace()
                for line in output:t.feed(line)
                v=t.finish(FRAMES[:1],{'0':BLOCKS['0']});self.assertEqual(v['stream_counts'],counts([2,15,2,9,8,1,1]));self.assertEqual(v['frames']['0']['ctus']['0']['termination'],1);self.assertEqual(v['frames']['0']['outside_ctu']['termination'],1)

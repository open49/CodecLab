import re, subprocess, json, shutil
from pathlib import Path

def tool(name):
    local=Path(__file__).resolve().parents[1]/'tools'/f'{name}.exe'
    return str(local) if local.exists() else shutil.which(name) or name

def run(name,args):
    p=subprocess.run([tool(name),*map(str,args)],capture_output=True,creationflags=getattr(subprocess,'CREATE_NO_WINDOW',0))
    if p.returncode: raise RuntimeError(p.stderr.decode(errors='replace')[-4000:])
    return p

NAMES={0:'TRAIL_N',1:'TRAIL_R',2:'TSA_N',3:'TSA_R',4:'STSA_N',5:'STSA_R',6:'RADL_N',7:'RADL_R',8:'RASL_N',9:'RASL_R',16:'BLA_W_LP',17:'BLA_W_RADL',18:'BLA_N_LP',19:'IDR_W_RADL',20:'IDR_N_LP',21:'CRA',32:'VPS',33:'SPS',34:'PPS',35:'AUD',36:'EOS',37:'EOB',38:'FD',39:'PREFIX_SEI',40:'SUFFIX_SEI'}
def scan(data):
    matches=list(re.finditer(b'\x00\x00\x00\x01|\x00\x00\x01',data)); out=[]
    for i,m in enumerate(matches):
        end=matches[i+1].start() if i+1<len(matches) else len(data); h=m.end()
        if end-h<2: continue
        a,b=data[h:h+2]; t=(a>>1)&63
        out.append(dict(offset=m.start(),header=h,end=end,size=end-m.start(),type=t,name=NAMES.get(t,f'NAL_{t}'),layer=((a&1)<<5)|(b>>3),tid_plus1=b&7,forbidden=a>>7))
    return out

def analyze(path):
    data=Path(path).read_bytes(); nals=scan(data)
    if not nals: raise ValueError('No Annex B NAL units found')
    probe=json.loads(run('ffprobe',['-v','error','-select_streams','v:0','-show_streams','-show_frames','-of','json',path]).stdout)
    streams=probe.get('streams',[])
    if not streams or streams[0].get('codec_name')!='hevc': raise ValueError('Not a recognized HEVC stream')
    trace=run('ffmpeg',['-hide_banner','-loglevel','info','-i',path,'-map','0:v:0','-c:v','copy','-bsf:v','trace_headers','-f','null','-']).stderr.decode(errors='replace')
    groups=[]; current=None
    for line in trace.splitlines():
        if 'trace_headers @' not in line: continue
        s=line.split('] ',1)[-1].strip()
        m=re.match(r'(\d+)\s+(\S+)\s+([01]+)\s+=\s+(-?\d+)',s)
        if m:
            if current is None: current={'name':'Header','fields':[]}; groups.append(current)
            current['fields'].append(dict(bit=int(m[1]),name=m[2],bits=m[3],value=int(m[4])))
        elif s and not s.startswith('Packet:'):
            current={'name':s,'fields':[]}; groups.append(current)
    return dict(path=str(path),stream=streams[0],frames=probe.get('frames',[]),nals=nals,headers=[g for g in groups if g['fields']])

def frame(path,index):
    return run('ffmpeg',['-v','error','-i',path,'-vf',f'select=eq(n\\,{index})','-frames:v','1','-f','image2pipe','-vcodec','png','-']).stdout

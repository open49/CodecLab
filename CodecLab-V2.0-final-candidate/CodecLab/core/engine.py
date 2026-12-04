import re, subprocess, json, shutil, hashlib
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
    probe=json.loads(run('ffprobe',['-v','error','-select_streams','v:0','-show_streams','-show_frames','-show_packets','-of','json',path]).stdout)
    streams=probe.get('streams',[])
    if not streams or streams[0].get('codec_name')!='hevc': raise ValueError('Not HEVC')
    mixed=probe.get('packets_and_frames',[])
    packets=probe.get('packets',[x for x in mixed if x.get('type')=='packet'])
    frames=probe.get('frames',[x for x in mixed if x.get('type')=='frame'])
    trace=run('ffmpeg',['-hide_banner','-loglevel','info','-i',path,'-map','0:v:0','-c:v','copy','-bsf:v','trace_headers','-f','null','-']).stderr.decode(errors='replace')
    groups=[]; current=None; packet=-1; trace_sizes=[]
    for line in trace.splitlines():
        if 'trace_headers @' not in line: continue
        s=line.split('] ',1)[-1].strip()
        if s.startswith('Packet:'):
            packet+=1; current=None; m=re.search(r'Packet: (\d+) bytes',s); trace_sizes.append(int(m[1]) if m else -1); continue
        if s=='Extradata': current=None; continue
        m=re.match(r'(\d+)\s+(\S+)\s+([01]+)\s+=\s+(-?\d+)',s)
        if m:
            if current is None: continue
            current['fields'].append(dict(bit=int(m[1]),name=m[2],bits=m[3],value=int(m[4])))
        elif s:
            current=dict(name=s,fields=[],packet=packet); groups.append(current)
    groups=[g for g in groups if g['fields']]
    def vals(g): return {f['name']:f['value'] for f in g['fields']}
    from collections import defaultdict
    from bisect import bisect_left
    starts=[n['header'] for n in nals]; by_packet=defaultdict(list); warnings=[]
    for j,g in enumerate(groups):
        if g['packet']>=0 and 'nal_unit_type' in vals(g): by_packet[g['packet']].append(j)
    packet_map={}; pictures={}; slice_map=defaultdict(list); sps={}; pps={}; prev=None
    aligned=len(trace_sizes)==len(packets) and all(a==int(b.get('size',-2)) for a,b in zip(trace_sizes,packets))
    if not aligned: warnings.append('Trace/packet mismatch: syntax mapping disabled')
    for i,p in enumerate(packets):
        if 'pos' not in p: continue
        pos=int(p['pos']); end=pos+int(p['size']); ids=list(range(bisect_left(starts,pos),bisect_left(starts,end))); packet_map[pos]=i
        for n in ids: nals[n]['packet']=i
        gs=by_packet[i]; types=[vals(groups[j]).get('nal_unit_type') for j in gs]
        if not aligned or types!=[nals[n]['type'] for n in ids]:
            if aligned: warnings.append(f'Packet {i}: NAL/trace mismatch')
            prev=None; sps.clear(); pps.clear(); continue
        for n,j in zip(ids,gs):
            nal=nals[n]; nal['header_index']=j; groups[j]['nal_index']=n; v=vals(groups[j]); t=nal['type']
            if nal['layer']!=0: continue
            if t<32 and 'first_slice_segment_in_pic_flag' in v:
                slice_map[i].append(dict(nal_index=n,ctu_address=0 if v['first_slice_segment_in_pic_flag'] else v.get('slice_segment_address'),slice_type=v.get('slice_type'),dependent=v.get('dependent_slice_segment_flag',0)))
            if t==33: sps[v.get('sps_seq_parameter_set_id')]=v
            elif t==34: pps[v.get('pps_pic_parameter_set_id')]=v
            elif t<32 and v.get('first_slice_segment_in_pic_flag')==1:
                pp=pps.get(v.get('slice_pic_parameter_set_id'),{}); sp=sps.get(pp.get('pps_seq_parameter_set_id'),{}); lsb=v.get('slice_pic_order_cnt_lsb'); poc=None
                if t in (19,20): poc=0; lsb=0
                elif t in (16,17,18): poc=lsb
                elif lsb is not None and prev is not None and 'log2_max_pic_order_cnt_lsb_minus4' in sp:
                    mod=1<<(sp['log2_max_pic_order_cnt_lsb_minus4']+4); old=prev%mod; msb=prev-old
                    if lsb<old and old-lsb>=mod//2: msb+=mod
                    elif lsb>old and lsb-old>mod//2: msb-=mod
                    poc=msb+lsb
                if nal['tid_plus1']==1 and t not in (6,7,8,9): prev=poc
                pictures[i]=dict(poc=poc,poc_lsb=lsb,first_slice_nal=n)
    for i,f in enumerate(frames):
        f['display_index']=i; d=packet_map.get(int(f.get('pkt_pos',-1))); f['decode_index']=d
        f.update(pictures.get(d,{})); f['slices']=slice_map.get(d,[]); f['nal_indices']=[n for n in range(bisect_left(starts,int(f.get('pkt_pos',-1))),bisect_left(starts,int(f.get('pkt_pos',-1))+int(f.get('pkt_size',0))))] if d is not None else []
    from core.picture_identity import identities
    if not identities(frames,nals):
        for f in frames:f.pop("sequence_id",None)
    return dict(path=str(Path(path).resolve()),source_sha256=hashlib.sha256(data).hexdigest(),stream=streams[0],frames=frames,nals=nals,headers=groups,warnings=warnings)

def frame(path,index,plane='Color'):
    vf=f'select=eq(n\\,{index})'
    if plane in ('Y','Cb','Cr'):
        # Return the native plane; the GUI scales chroma for display.
        vf+=',extractplanes='+{'Y':'y','Cb':'u','Cr':'v'}[plane]
    elif plane!='Color':raise ValueError('Unsupported plane')
    return run('ffmpeg',['-v','error','-i',path,'-vf',vf,'-frames:v','1','-f','image2pipe','-vcodec','png','-']).stdout

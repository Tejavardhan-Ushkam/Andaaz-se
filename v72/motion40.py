import json,re,subprocess
import numpy as np
import v2_engine as v
PROMPT="""Compare these eight frames in order. Identify the moving carrier immediately around the middle of this sequence. Follow it from pickup to destination. Ignore stationary objects and actions already ending at the start. Ignore writing. No ingredient or recipe guesses. Distinguish hands holding a vessel from fingertips directly carrying material. Identify a finger pinch by fingertips closing together at a source, moving over the destination, then opening or rubbing there. A hand gripping a utensil is not a pinch. A lump is a drop. Describe a motion even if individual grains cannot be seen. Never infer a weight or standard volume. For spoon fill inspect the loaded spoon BEFORE tipping. Half means roughly half the bowl filled, level means flat at the rim, heaped means a mound above it. Use unknown for an obscured rim, an edge-on view or a spoon already tipping. Ignore a spoon resting in the destination.
Distinguish wide plates, cups and small dishes from spoons. Report a spoon only when a narrow handle joins a small scoop, and use portion unknown unless the rim and contents are clearly visible before release. One JSON object only. Use true booleans for visible spoon features, false otherwise. Choose one value per field:
{"handle_visible":false,"loaded_rim_visible":false,"tool":"fingers|spoon|plate|cup|bowl|bottle|other|unknown","action":"drop|pour|pinch|tip|scoop|knead|mix|unknown","target":"mixing_bowl|pan|other|unknown","pickup":null,"over_target":null,"after":null,"portion":"half|level|heaped|pinch|unknown","change":"particles|stream|new_piece|finger_opening|none|unclear","reason":"brief visible evidence"}
Use frame numbers 1-8 for the pickup, release over the target, and aftermath. Use null for an unseen phase. An ambiguous movement should remain unknown."""
def ff(args,data=None):
    return subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-threads','1','-filter_threads','1',*args],input=data,stdout=subprocess.PIPE,timeout=30,check=True).stdout
def decode(path):
    dims=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',str(path)],timeout=10)
    w,h=map(int,dims.strip().split(b','))
    return np.frombuffer(ff(['-i',str(path),'-frames:v','1','-f','rawvideo','-pix_fmt','rgb24','-']),np.uint8).reshape(h,w,3)
def encode(a,p):
    h,w=a.shape[:2]
    ff(['-f','rawvideo','-pix_fmt','rgb24','-s',f'{w}x{h}','-i','-','-frames:v','1','-q:v','2','-y',str(p)],a.tobytes())
def region(images):
    # Find a single stable rectangle. Weight repeated local movement around the middle;
    # suppress frame-wide brightness changes and fixed borders.
    _,h,w,_=images.shape
    luma=images[:,::4,::4].astype(np.float32).mean(axis=3)
    diff=np.diff(luma,axis=0)
    diff-=np.median(diff,axis=(1,2),keepdims=True)
    motion=np.clip(np.abs(diff)-12,0,65)
    weights=np.array([.2,.55,1,1,1,.65,.25])
    heat=np.average(motion,axis=0,weights=weights)
    if heat.mean()<.3 or np.mean(heat>10)>.55:return None
    y,x=np.indices(heat.shape)
    heat*=np.clip(1.25-1.9*((x*4/w-.5)**2+(y*4/h-.5)**2),.35,1)
    total=heat.sum()
    if total<=0:return None
    cx,cy=(x*heat).sum()*4/total,(y*heat).sum()*4/total
    cw,ch=int(w*.60)//2*2,int(h*.75)//2*2
    left=int(np.clip(cx-cw/2,0,w-cw))//2*2
    top=int(np.clip(cy-ch/2,0,h-ch))//2*2
    if heat[top//4:(top+ch)//4,left//4:(left+cw)//4].sum()/total<.60:return None
    return left,top,cw,ch
def crops(frames,root):
    # All eight JPEGs come from the same scaled burst. Decode and encode each sequence once.
    if len(frames)!=8:return None,None
    dims=subprocess.check_output(['ffprobe','-v','error','-select_streams','v:0','-show_entries','stream=width,height','-of','csv=p=0',str(frames[0].path)],timeout=10)
    w,h=map(int,dims.strip().split(b','))
    if not (0<w<=640 and 0<h<=640):return None,None
    data=b''.join(f.path.read_bytes() for f in frames)
    buf=ff(['-f','mjpeg','-i','pipe:0','-threads','1','-f','rawvideo','-pix_fmt','rgb24','-'],data)
    if len(buf)!=8*w*h*3:return None,None
    rgb=np.frombuffer(buf,np.uint8).reshape(8,h,w,3)
    box=region(rgb)
    if box is None:return None,None
    x,y,cw,ch=box
    ff(['-f','rawvideo','-pix_fmt','rgb24','-s',f'{cw}x{ch}','-i','pipe:0','-threads','1','-q:v','2','-y',str(root/'crop%d.jpg')],rgb[:,y:y+ch,x:x+cw].tobytes())
    out=[v.Frame(f.id,f.time,root/f'crop{i}.jpg') for i,f in enumerate(frames,1)]
    if not all(f.path.is_file() and f.path.stat().st_size for f in out):return None,None
    return out,box
def parse(c):
    if c.get('stopReason')!='end_turn':return {}
    try:r=json.loads(re.sub(r'^`{3}(?:json)?\s*|\s*`{3}$','',c['text'].strip(),flags=re.I))
    except ValueError:return {}
    if isinstance(r,list) and len(r)==1:r=r[0]
    if not isinstance(r,dict):return {}
    if len(r)==1 and isinstance(r.get('gesture'),dict):r=r['gesture']
    if not isinstance(r.get('tool'),str) or not isinstance(r.get('action'),str):return {}
    for k in ('tool','target','action','portion','change'):
        if not isinstance(r.get(k),str):r[k]='unknown'
        r[k]=r[k].strip().lower().replace(' ','_')
    if r['tool'] in ('plate','cup','ramekin','dish','small_bowl','container'):r['tool']='bowl'
    if r['target'] in ('pot','wok','skillet','saucepan'):r['target']='pan'
    if r['target']=='bowl':r['target']='mixing_bowl'
    if isinstance(r.get('frames'),list) and len(r['frames'])==3:
        for key,value in zip(('pickup','over_target','after'),r['frames']):r.setdefault(key,value)

    for k in ['pickup','over_target','after']:
        m=re.fullmatch(r'(?:frame\s*)?([1-8])',str(r.get(k)).strip(),re.I)
        if m:r[k]=int(m[1])
    return r

def normalize(c):
    r=parse(c)
    if not r:raise ValueError('empty')
    tool=r.get('tool');act=r.get('action');target=r.get('target');change=r.get('change')
    if tool=='spoon':
        if r.get('handle_visible') is not True:r['portion']='unknown'
        if r.get('loaded_rim_visible') is not True:r['portion']='unknown'
    ids=[r.get(k) for k in ('pickup','over_target','after')]
    ordered=all(type(i)==int and 1<=i<=8 for i in ids) and ids[0]<ids[1]<ids[2]
    pinch=tool=='fingers' and act=='pinch' and change in ('finger_opening','particles') and r.get('portion')=='pinch'
    other=(tool in ('spoon','bowl','bottle') and act in ('tip','pour','drop') and change in ('particles','stream','new_piece','falling') or
           tool=='fingers' and act=='drop' and change=='new_piece')
    portion='pinch' if pinch else r.get('portion') if tool=='spoon' and r.get('portion') in ('half','level','heaped') else None
    decision='candidate' if ordered and (pinch or other) else 'missing ordered phases' if not ordered else 'unconfirmed'
    return dict(handle_visible=r.get('handle_visible') is True,tool=tool,action=act,target=target,frames=ids,decision=decision,change=change,
                portion_candidate=portion if decision=='candidate' else None)

def unify(full,zoom,times):
    # A crop cannot create a destination. Only borrow it from a complete same-action
    # full-frame track with overlapping time and no contradictory completed track.
    if len(zoom)!=2 or not all(x and x['decision']=='candidate' for x in zoom):return None
    a,b=zoom
    if a['tool']!=b['tool'] or a['action']!=b['action'] or not a['portion_candidate'] or a['portion_candidate']!=b['portion_candidate']:return None
    known=('pan','mixing_bowl')
    if any(x['target'] not in (*known,'other','unknown',None) for x in zoom):return None
    valid=[x for x in full if x and x['decision']=='candidate']
    if not valid or any(x['tool']!=a['tool'] or x['action']!=a['action'] or x['portion_candidate'] not in (None,a['portion_candidate']) for x in valid):return None
    anchors=[x for x in valid if x['target'] in known]
    if not anchors or any(x['target'] in known and x['target']!=anchors[0]['target'] for x in anchors+zoom):return None
    at=[times[x['frames'][1]-1] for x in valid+zoom]
    if max(at)-min(at)>.65:return None
    return [dict(x,target=anchors[0]['target'],context_frames=[z['frames'] for z in anchors]) for x in zoom]

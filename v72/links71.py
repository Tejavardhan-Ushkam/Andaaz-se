"""Monotonic matching with direction, interval and unrelated activity checks."""
from functools import lru_cache
import re,subprocess,json
import engine70 as old
from perception71 import *
def anchors(r,claims,tr,recaps):
    rows=[]
    for i,s in enumerate(r['steps']):
        sid=s.get('speech_anchor')
        if not sid:continue
        removal=s['action_type'] in ('remove','serve','drain','take out') or re.match(r'^(?:remove|take out|drain|serve|निकाल)',s['instruction'],re.I)
        if not removal and s['action_type'] not in ('add','put','pour','transfer','place'):continue
        refs=[x for x in s['audio_evidence'] if x['id']==sid]
        if not refs:continue
        ref=refs[0]
        c=next((x for x in claims if v.claim_identity(x)==ref.get('claim_key')),None)
        text=ref['text']
        t=c['time'] if c else (ref['start_seconds']+ref['end_seconds'])/2
        target=re.search(r'\b(?:into|to|in|over) (?:the |a )?(pan|pot|bowl|plate)\b',s['instruction'],re.I)
        quote=c.get('quote','') if c else ''
        kind='pinch' if re.search(r'pinch|चुटकी|చిటికెడు',text,re.I) else ''
        rows.append(dict(step=i,segment=sid,t=round(t,3),quantity=quote,kind=kind,foods=s.get('foods',[]),
            direction='out_of' if removal else 'into',target=target[1].lower() if target else '',past=bool(re.search(r'डाल दिया|डाल दी|already added|just added',text,re.I))))
    out=old.spoken_intents(tr,rows,recaps)
    for x in out:x.setdefault('direction','into')
    return out

def weight(x,y):
    z=y['interval']
    dt=max(z['start']-x['t'],min(0,z['end']-x['t']))
    if not (-20<=dt<=12 if x['past'] else -12<=dt<=20):return 0
    if x['direction']!=y['direction']:return 0
    if x['direction']=='into' and y['kind'] in ('remove','serve'):return 0
    if x['target'] and x['target']!=y['target']:return 0
    if x['kind'] and x['kind']!=y['kind']:return 0
    if y['kind']=='pinch' and (set(x['foods']) & {'water','milk','oil','ghee'} or re.search('cup|gram|spoon|चम्मच',x['quantity'],re.I)):return 0
    return 1-abs(dt)/24-min(.25,abs(x['t']-y['time'])/45)+.12*bool(x['step'] is not None)

def bind(a,events):
    b=[]
    for y in sorted((q for q in events if q['valid']),key=lambda z:z['time']):
        dup=next((z for z in b if z['direction']==y['direction'] and z['target']==y['target'] and
              (abs(z['time']-y['time'])<1 or min(z['interval']['end'],y['interval']['end'])>max(z['interval']['start'],y['interval']['start']))),None)
        if dup:
            if dup['kind']!=y['kind']:dup.update(conflict=True,contrast=False)
            elif y['interval']['end']-y['interval']['start']>dup['interval']['end']-dup['interval']['start'] and not dup.get('conflict'):
                dup.update(y)
            continue
        b.append(dict(y))
    @lru_cache(None)
    def dp(i,j):
        if i>=len(a) or j>=len(b):return 0,()
        options=[dp(i+1,j),dp(i,j+1)]
        score=weight(a[i],b[j])
        if score>0:
            w,path=dp(i+1,j+1)
            options.append((w+score,((i,j),)+path))
        return max(options,key=lambda v0:v0[0])
    links=[dict(x,status='speech_only') for x in a]
    for i,j in dp(0,0)[1]:
        x,y=a[i],b[j]
        margin=weight(x,y)-max([0]+[weight(z,y) for z in a if z is not x]+[weight(x,z) for z in b if z is not y])
        confirmed=y['contrast'] and margin>.12 and abs(x['t']-y['time'])<=12 and not y.get('conflict')
        links[i].update(status='supported' if confirmed else 'probable',event=y,lag=round(y['time']-x['t'],3),margin=round(margin,3))
    return links

def attach(r,links):
    for x in links:
        if x['step'] is None:continue
        s=r['steps'][x['step']]
        s.setdefault('transfer_evidence',[]).append(x)
        if x['status']=='speech_only':continue
        y=x['event'];z=y['interval']
        if x['margin']>.08 and abs(x['lag'])<=12 and not y.get('conflict'):
            s.update(start=z['start'],end=z['end'],watch_from=max(0,z['start']-.8),time_source='transfer_'+x['status'])
        if x['status']=='supported':
            s['audio_evidence_status']='speech_visual_candidate'
            s['gesture_review']=dict(time=y['time'],target=y['target'],tool={'pinch':'fingers','spoon':'spoon','pour':'vessel'}.get(y['kind'],'unknown'),basis='ordered event and comparison windows',amount_hint=None)
            if y['kind']=='pinch' and len(x['foods'])==1 and x['quantity']:
                for item in r['ingredients']:
                    if item['name']==x['foods'][0] and item.get('quantity_source')=='speech_vague':
                        item.update(spoken_amount=item.get('amount'),amount='About a pinch',quantity_source='visual_estimate')
                        s['gesture_review']['amount_hint']='About a pinch'
                        s['instruction']=re.sub('^Add a little ','Add a pinch of ',s['instruction'])
                        s['visual_cue']='Sprinkle it in with your fingertips.'

def controls(caps,a,starts,length):
    out=[]
    for c in caps:
        t=c['seconds']
        if not re.search(r'\b(?:stir\w*|knead\w*|chop\w*|cut\w*|whisk\w*|fetch\w*|clean\w*|wash\w*|prep\w*|waiting)\b',c['activity'],re.I):continue
        left=max(0,t-1.5)
        if left+3.6>length or any(abs(left-p)<3.6 for p in starts+out):continue
        if any(left<=x['t']+(12 if x['past'] else 20) and left+3.6>=x['t']-(20 if x['past'] else 12) for x in a):continue
        if any(re.search(r'pour|add|sprinkle|transfer|drop|pinch',r['activity']+' '+r['caption'],re.I) for r in caps if left<=r['seconds']<=left+3.6):continue
        out.append(left)
        if len(out)==3:break
    return out if len(out)==3 else []

def inspect(video,root,frames,caps,runner,a,d,duration):
    starts=[];groups=[];prompts=[]
    proposals=[]
    for x in sorted(a,key=lambda q:(not q['kind'],q['step'] is None)):
        proposals.append((x['t'],bool(x['kind'] or re.search(r'thoda|थोड़|थोड़|little|కొంచెం',x['quantity'],re.I) and not set(x['foods'])&{'water','milk','oil'})))
    for q in d.get('transfers',[]) if isinstance(d.get('transfers'),list) else []:
        f=near(q.get('seconds'),frames) if isinstance(q,dict) else None
        if f:proposals.append((f.time,False))
    # Search for the action indicated by the frames, including delayed narration.
    for cap in caps:
        if re.search(r'pour|sprinkl|drizzl|pinch|transferr|dropping',cap.get('activity',''),re.I):
            if any(-12<=cap['seconds']-x['t']<=20 for x in a):
                proposals.append((cap['seconds'],bool(re.search('pinch',cap['activity'],re.I))))
    slots=max(0,runner.cap-len(runner.nova.calls)-6)
    for t,pinch in proposals:
        if len(groups)>=slots:break
        length=min(duration,1.6 if pinch else 3.6)
        pos=round(max(0,min(duration-length,t-(.6 if pinch else 1.5))),3)
        if any(abs(pos-u)<1 for u in starts):continue
        starts.append(pos);prompts.append(PINCH if pinch else VERIFY)
        groups.append((pos,length,pinch))
    # A distinct, non-overlapping comparison set calibrates each prompt once.
    checks=[];check_prompts=[]
    for question in dict.fromkeys(prompts):
        if len(groups)+len(checks)+3>runner.cap-len(runner.nova.calls)-1:break
        selected=controls(caps,a,starts+checks,duration)
        checks.extend(selected);check_prompts.extend([question]*len(selected))
    groups.extend((p,3.6,False) for p in checks)
    prompts.extend(check_prompts)
    def decode(pair):
        i,(p,length,pinch)=pair
        try:
            g=[]
            for j in range(2 if pinch else 1):
                size=length/2 if pinch else length
                b=e.burst(video,root/f'burst{i}-{j}',p+j*size,size,i*2+j)
                if pinch and len(b)==8:
                    folder=root/f'crop{i}-{j}';folder.mkdir()
                    try:z,_=e.crops(b,folder)
                    except (ValueError,OSError,subprocess.SubprocessError):z=None
                    if z:
                        from PIL import Image
                        for f,zoom in zip(b,z):
                            with Image.open(f.path) as wide,Image.open(zoom.path) as crop:
                                thumb=crop.copy();thumb.thumbnail((240,wide.height))
                                joined=Image.new('RGB',(wide.width+thumb.width,wide.height))
                                joined.paste(wide);joined.paste(thumb,(wide.width,0))
                                joined.save(folder/f'pair-{f.id}.jpg')
                        b=[v.Frame(f.id,f.time,folder/f'pair-{f.id}.jpg') for f in b]
                g+=b
            return [old.stamp(f) for f in g]
        except (ValueError,OSError,subprocess.SubprocessError):return []
    with ThreadPoolExecutor(max_workers=runner.n) as pool:fs=list(pool.map(decode,enumerate(groups)))
    ids=[i for i,g in enumerate(fs) if len(g)>=3]
    answers=runner.run([('verify',PRO,fs[i],prompts[i]) for i in ids])
    rows=[];neg=[]
    for i,answer in zip(ids,answers):
        for response in answer.get('alternatives',[answer]):
            if not isinstance(response,dict):continue
            y=verdict(response,fs[i]);y.update(start=groups[i][0],frames=len(fs[i]),probe='pinch' if prompts[i]==PINCH else 'general')
            (neg if i>=len(starts) else rows).append(y)
    rate=sum(y['answer']=='yes' for y in neg)/len(neg) if neg else None
    ok={}
    for y in rows:
        subset=[q for q in neg if q['probe']==y['probe']]
        ok[y['probe']]=len({q['start'] for q in subset})>=3 and all(q['answer']=='no' and q['observation'] for q in subset)
        y.update(contrast=bool(ok[y['probe']] and y['valid']))
    return rows,dict(windows=neg,positive_rate=rate,discriminative=ok)

def fingertip_track(full,crop):
    """Convert a compatible V4 crop + full-frame gesture into a probable event."""
    import motion40
    a,b=motion40.parse(full),motion40.parse(crop)
    if not a or not b:return None
    times=[f['time'] for f in full['frames']]
    if times!=[f['time'] for f in crop['frames']] or len(times)!=8:return None
    peaks=[]
    for d in (a,b):
        if d['tool']!='fingers' or d['action']!='pinch' or d.get('change') not in ('particles','finger_opening'):return None
        i,j,k=[d.get(key) for key in ('pickup','over_target','after')]
        if not all(type(u)==int for u in (i,j,k)) or not 1<=i<j<k<=8:return None
        peaks.append(times[j-1])
    if abs(peaks[0]-peaks[1])>.5 or a['target'] not in ('mixing_bowl','pan') or b['target'] not in ('other','unknown',a['target']):return None
    fs=[v.Frame(i,t,None) for i,t in enumerate(times)]
    return verdict(dict(kind='pinch',answer='yes',target=a['target'],source='fingers',direction='into',seconds=peaks,signal='particles',observation=b.get('reason') or 'Fingertips open over the vessel.'),fs)

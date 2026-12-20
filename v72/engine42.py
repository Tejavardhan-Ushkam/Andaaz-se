"""V4.2 private upload pipeline. One ASR per job, bounded concurrent vision requests."""
import os,json,hashlib,time,tempfile,subprocess,re,copy
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
from time import monotonic
from finish36 import clean,polish,review_indices
import v2_engine as v
import spoken37
import split41, refine42
import cook, v27_evidence as ev
from focus35 import merge,pair
from motion40 import PROMPT,normalize,unify,crops
from evidence31 import reconcile
PRO='amazon.nova-pro-v1:0'

def workers():
    try:
        mib=int(re.search(r'MemAvailable:\s+(\d+)',Path('/proc/meminfo').read_text())[1])//1024
    except Exception:mib=0
    return 2 if mib>=512 and os.environ.get('ANDAAZ_SERIAL')!='1' else 1

def burst(video,d,start,length,index):
    # Seek to a nearby keyframe and decode only this short range.
    d.mkdir()
    dt=max(.04,length/8)
    vf=f"select='isnan(prev_selected_t)+gte(t-prev_selected_t,{dt*.94})',scale=640:640:force_original_aspect_ratio=decrease:force_divisible_by=2,showinfo"
    p=subprocess.run(['ffmpeg','-nostdin','-hide_banner','-threads','1','-filter_threads','1',
        '-ss',str(start),'-i',str(video),'-t',str(length),'-map','0:v:0','-an','-vf',vf,
        '-fps_mode','vfr','-frames:v','8','-q:v','3','-threads','1',str(d/'%03d.jpg')],
        capture_output=True,text=True,timeout=40,check=True)
    times=[float(x) for x in re.findall(r'\bn:\s*\d+\s+pts:\s*-?\d+\s+pts_time:([\d.eE+-]+)',p.stderr)]
    files=sorted(d.glob('*.jpg'))
    if len(times)<len(files):return []
    return [v.Frame(1001+index*10+k,round(start+t,3),f) for k,(t,f) in enumerate(zip(times,files)) if 0<=t<length]

def schedule(claims,steps,duration):
    rank=[]
    for c in claims:
        if c.get('action_type')=='add' and c.get('ingredient'):
            rank.append((0 if c.get('kind')=='vague' else 1,float(c['time'])))
    for s in steps:
        if s.get('action_type')=='add':rank.append((2,float(s['start'])))
    chosen=[]
    for _,t in sorted(rank):
        if not 0<=t<duration or any(abs(t-x)<3 for x in chosen):continue
        chosen.append(t)
        if len(chosen)==3:break
    out=[]
    for t in sorted(chosen):
        length=min(duration,2 if t<1 else 3.2)
        start=max(0,min(t-1.22,duration-length))
        if not any(abs(start-x)<.8 for x,_ in out):out.append((round(start,3),length))
    return out

class Replay:
    def __init__(self,value):self.value=value
    def request(self,*a,**kw):return self.value

def infer(client,job,cache):
    stage,model,frames,limit,prompt=job
    meta=[dict(id=f.id,time=f.time) for f in frames]
    data=[f.path.read_bytes() for f in frames]
    digest=hashlib.sha256(json.dumps([stage,model,meta,limit,prompt]).encode()+b''.join(data)).hexdigest()
    if digest in cache:return dict(cache[digest],reused=True)
    call=dict(stage=stage,model=model,frames=meta,request_sha256=digest,usage={},text='',stopReason='failed')
    content=[{'text':prompt}]
    for n,(f,img) in enumerate(zip(frames,data),1):
        label=f'Frame ID {f.id}; video time {f.time:.3f} seconds' if stage in ('visual','timeline') else f'Frame {n}'
        content.extend([{'text':label},{'image':{'format':'jpeg','source':{'bytes':img}}}])
    tick=monotonic()
    try:
        res=client.converse(modelId=model,messages=[dict(role='user',content=content)],
            inferenceConfig=dict(maxTokens=limit,temperature=.1 if stage in ('visual','timeline') else 0.0))
        call.update(text=''.join(b.get('text','') for b in res['output']['message']['content']),
                    stopReason=res['stopReason'],usage=res.get('usage',{}))
        if call['stopReason']!='end_turn':call['rejected_reason']='Incomplete response'
    except Exception as ex:
        call['rejected_reason']=getattr(ex,'response',{}).get('Error',{}).get('Code',type(ex).__name__)
    call['seconds']=round(monotonic()-tick,3)
    return call

def batch(nova,jobs,n):
    # Workers only perform I/O. Reserve resources before dispatch and commit by input order.
    result=[None]*len(jobs)
    with ThreadPoolExecutor(max_workers=n) as pool:
        for i in range(0,len(jobs),n):
            futures=[];reserved_images=reserved_out=reserved_in=0
            for j in range(i,min(i+n,len(jobs))):
                stage,model,frames,limit,prompt=jobs[j]
                if (len(nova.calls)+len(futures)>=nova.MAX_CALLS or len(frames)>20 or
                    nova.images+reserved_images+len(frames)>nova.MAX_IMAGES or
                    nova.input+reserved_in>=nova.INPUT_SOFT_LIMIT or
                    nova.output+reserved_out+limit>nova.OUTPUT_LIMIT):
                    nova.budget_skipped+=1;continue
                reserved_images+=len(frames);reserved_out+=limit;reserved_in+=len(frames)*1700+1100
                futures.append((j,pool.submit(infer,nova.client,jobs[j],nova.cache)))
            ready=[(j,f.result()) for j,f in futures]
            for j,c in ready:
                nova.calls.append(c);nova.images+=len(c['frames'])
                nova.input+=c['usage'].get('inputTokens',0);nova.output+=c['usage'].get('outputTokens',0)
                if c.get('reused'):nova.reused+=1
                else:nova.fresh+=1
                if c['stopReason']=='end_turn':
                    try:
                        if c['stage']=='timeline':
                            from timeline import parse
                            result[j]=parse(c['text'])
                        elif c['stage']=='visual':
                            result[j]=v.parse_model_json(c['text'],'visual')
                        else:
                            r=normalize(c)
                            if r['decision']=='malformed':raise ValueError()
                            result[j]=r
                        nova.cache[c['request_sha256']]=dict(c)
                    except (TypeError,KeyError,ValueError):c['rejected_reason']='Invalid model format'
                nova.save_raw(nova.report())
            if ready:nova.save_cache(nova.cache)
    return result

def condense(r):
    steps=[]
    for s in r['steps']:
        text=s['instruction'].strip()
        if steps and re.fullmatch(r'(?:the )?(?:dough|dish|recipe) (?:was made|is prepared)\.?',text,re.I) and not s.get('visual_cue'):
            steps[-1].setdefault('closing_notes',[]).append(s);continue
        match=re.fullmatch(r'Add a little (?:more )?([a-z ]+)\.',text,re.I)
        if match and steps and s.get('action_type')=='add':
            name=match[1].lower();last=steps[-1]
            old=last['instruction'].lower()
            if (last.get('action_type')=='add' and old in ('add a little '+name+'.','add a little more '+name+'.','add the '+name+' a little at a time.')
                and not any(x.get(k) for x in (last,s) for k in ('gesture','readiness_evidence','gesture_review','movement_candidate','change_evidence'))
                and not any((x.get('gesture_review') or {}).get('amount_hint') for x in (last,s))
                and not (last.get('visual_cue') and s.get('visual_cue') and last['visual_cue']!=s['visual_cue'])):
                last.setdefault('repeat_steps',[]).append(copy.deepcopy(s))
                last['instruction']='Add the '+name+' a little at a time.'
                last['end']=max(last['end'],s['end'])
                if s.get('visual_cue') and not last.get('visual_cue'):
                    for k in ('visual_cue','watch_from','gesture_review'):
                        if k in s:last[k]=s[k]
                for k in ('audio_evidence','visual_frames'):
                    last[k]=(last.get(k) or [])+(s.get(k) or [])
                continue
        steps.append(s)
    r['steps']=steps
    return r

def soft_links(recipe,claims,bursts,first,idx,second):
    # Partial views can provide a playback location without assigning an amount.
    other=dict(zip(idx,second))
    for i,(group,row) in enumerate(zip(bursts,first)):
        if not row or row.get("action") not in ("tip","drop","pour","pinch"):continue
        if row.get("tool") not in ("bowl","spoon","fingers"):continue
        b=other.get(i)
        if b and (b.get("tool")!=row["tool"] or b.get("target")!=row.get("target") or b.get("action") not in ("tip","drop","pour","pinch")):continue
        first_time,last_time=group[0].time,group[-1].time
        nearby=[c for c in claims if c.get('action_type')=='add' and c.get('ingredient') and first_time-.4<=c['time']<=last_time+.4]
        if len(nearby)!=1:continue
        c=nearby[0]
        hits=[s for s in recipe['steps'] if s.get('action_type')=='add' and any(
            (a.get('claim_key') or a.get('id'))==(c.get('claim_key') or c.get('id')) for a in s.get('audio_evidence',[]))]
        if len(hits)!=1:continue
        s=hits[0]
        if any(s.get(k) for k in ('visual_cue','gesture_review','gesture','readiness_evidence')):continue
        s['movement_candidate']=dict(time=first_time,tool=row['tool'],timing_only=True)
        s['watch_from']=first_time
        if row['tool']=='bowl' and row.get('target')=='mixing_bowl':
            s['visual_cue']='Watch how the cook tilts the bowl.'
    return recipe

def generate_recipe(transcript,video,save_raw,client=None,cache=None,save_cache=None):
    duration=float(transcript['duration'])
    if not 0<duration<=300:raise ValueError('Expected 0–300s video')
    n=workers();tick=monotonic();timings={}
    nova=v.Nova(save_raw,client,cache,save_cache)
    with tempfile.TemporaryDirectory(prefix='andaaz35-') as d:
        root=Path(d);short=duration<=15
        interval=max(.65,duration/10) if short else max(3.5,duration/42)
        def decode():
            start=monotonic()
            out=v.extract_frames(video,root/'broad',interval=interval,edge=640 if short else 512)
            timings['coarse_decode']=round(monotonic()-start,3);return out[:42]
        with ThreadPoolExecutor(max_workers=1) as bg:
            future=bg.submit(decode) if n>1 else None
            title,claims=v.interpret_speech(transcript,nova)
            claims=spoken37.recover(transcript,cook.bridge(transcript,claims))
            claims=split41.indic(transcript,split41.recover(transcript,claims))
            timings['speech_interpretation']=round(monotonic()-tick,3)
            frames=future.result() if future else decode()
        size=len(frames) if short else 7
        groups=[frames[i:i+size] for i in range(0,len(frames),size) if len(frames[i:i+size])>=2]
        t=monotonic()
        responses=batch(nova,[('visual',v.MODEL,g,1450 if short else 1050,ev.visual_prompt(False,short)+refine42.EXTRA) for g in groups],n)
        timings['coarse_wall']=round(monotonic()-t,3)
        events=[];states=[];gestures=[];direct=[]
        for group,response in zip(groups,responses):
            if not response:continue
            try:e,g,st=ev.observe_batch(group,Replay(response),short=short)
            except (ValueError,TypeError,AttributeError,KeyError,IndexError):continue
            events.extend(e);states.extend(st)
            direct.extend(ev.validate_states(response.get("states",[]),group))
            # A broad observation can support playback, never supply a new precise measure.
            for x in g:
                if x['end']-x['start']>4 or x.get('demonstration'):continue
                x['portion_role_validated']=False
                if x['kind'] in ev.PRECISE:
                    x['kind']='spoon_unclear' if x['utensil']=='spoon' else 'pour'
                    x['observation']='Watch the addition in the video.'
                gestures.append(x)
        if not events and not gestures and states:
            s=states[-1]
            events.append(dict(action_type='check',object=s['object'],container='unknown',ingredient='',
                instruction='Check the texture and appearance.',cue=s['cue'],frames=s['frames'],start=s['start'],end=s['end']))
        for e in events:
            e['evidence_schema']='v27'
            for s in states:
                if e['object']==s['object'] and e['start']<=s['end']<=e['end'] and not e.get('cue'):e['cue']=s['cue']
        # Prefer word-anchored additions. Avoid a second generic instruction for the same gesture.
        base=v.build_recipe(title,claims,events,ev.dedupe_transfers(gestures) if not claims else [],transcript)
        base=cook.finish(v.polish_recipe(cook.transitions(base,states,events)),transcript)
        raw=nova.report();raw['speech_claims']=[{k:x for k,x in c.items() if k!='source'} for c in claims]
        try:base=reconcile(base,raw)
        except (ValueError,TypeError,KeyError,AttributeError,IndexError):raw['state_warning']='Malformed observation'
        windows=schedule(claims,base['steps'],duration)
        t=monotonic();bursts=[]
        for i,(start,length) in enumerate(windows):
            try:g=burst(video,root/str(i),start,length,i)
            except (subprocess.SubprocessError,ValueError):continue
            if len(g)==8:bursts.append(g)
        timings['focused_decode']=round(monotonic()-t,3)
        t=monotonic()
        # Evaluate the same blind full-frame prompt on two model families.
        full=batch(nova,[('focus',m,g,240,PROMPT) for g in bursts for m in (v.MODEL,PRO)],n)
        first,second=full[::2],full[1::2]
        idx=list(range(len(bursts)));pairs=[];views=[]
        for i,(a,b,group) in enumerate(zip(first,second,bursts)):
            times=[f.time for f in group]
            record={'window':i,'times':times,'mode':'full'}
            views.append(record)
            if not a or not b:record['mode']='incomplete';continue
            why,track=pair(a,b,times[0],times)
            if refine42.zoom_needed(a,b,track,claims,times):
                if nova.images+16<=nova.MAX_IMAGES and len(nova.calls)+2<=nova.MAX_CALLS and nova.input<nova.INPUT_SOFT_LIMIT:
                    folder=root/f'crop-{i}';folder.mkdir()
                    try:zoom,box=crops(group,folder)
                    except (OSError,ValueError,subprocess.SubprocessError):zoom,box=None,None
                    record['crop']=box
                    if zoom:
                        cropped=batch(nova,[('crop',m,zoom,240,PROMPT) for m in (v.MODEL,PRO)],n)
                        record['zoom']=cropped
                        match=unify([a,b],cropped,times)
                        if match:
                            a,b=match;record['mode']='motion+context'
                else:record['crop_skipped']='budget'
            pairs.append((a,b,times[0],times))
        timings['focus_wall']=round(monotonic()-t,3)
        r=soft_links(merge(base,raw,pairs),claims,bursts,first,idx,second)
        r=polish(condense(clean(r)))
        r=refine42.dedupe(refine42.edit(spoken37.finish(r,transcript,claims)))
        changes=refine42.attach(r,events,direct)
        raw['visible_changes']=changes
        summary=r['evidence_summary']
        summary.update(visible_changes=len(changes),crop_checks=sum('zoom' in x for x in views),displayed_cues=sum(bool(s.get('visual_cue')) for s in r['steps']),
                       remaining_timing_links=sum(bool(s.get('movement_candidate')) for s in r['steps']))
        if summary['paired_candidates']:r['coverage_status']='multimodal_draft'
        r['engine_revision']='4.2'
        if nova.budget_skipped or any(c.get('rejected_reason') for c in nova.calls):
            r['coverage_status']='partial_review'
        timings['fusion_total']=round(monotonic()-tick,3)
        timings['vision_request_sum']=round(sum(c.get('seconds',0) for c in nova.calls if not c.get('reused')),3)
        raw.update(nova.report())
        raw.update(engine_revision='4.2',workers=n,timing_seconds=timings,dense_windows=windows,
            quality=dict(r['evidence_summary'],steps=len(r['steps']),focus_windows=len(bursts),pro_checks=len(idx),
                         completed_pairs=len(pairs),readiness_cues=sum(bool(s.get('readiness_evidence')) for s in r['steps'])),
            views=views,focus_indices=idx,pair_audit=r['v34_audit'],focus_lite=first,focus_pro=second)
        save_raw(raw)
        return r

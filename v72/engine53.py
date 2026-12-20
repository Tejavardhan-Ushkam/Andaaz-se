"""V5 private studio. One holistic plan, then bounded blind gesture checks."""
import tempfile,subprocess,re
from pathlib import Path
from time import monotonic
from concurrent.futures import ThreadPoolExecutor
from engine42 import batch,workers,burst,schedule,soft_links,PRO,PROMPT,unify,crops,pair,merge,v,refine42
import timeline,measures,integrated,roles

def generate_recipe(transcript,video,save_raw,client=None,cache=None,save_cache=None):
    duration=float(transcript['duration'])
    if not 0<duration<=300:raise ValueError('Video duration out of range')
    n=workers();tick=monotonic();timings={}
    nova=v.Nova(save_raw,client,cache,save_cache)
    with tempfile.TemporaryDirectory(prefix='andaaz50-') as d:
        root=Path(d)
        ledger,recaps=measures.ledger(transcript)
        frames=v.extract_frames(video,root/'wide',interval=max(.32,duration/18),edge=512)[:18]
        timings['decode']=round(monotonic()-tick,3)
        plan=timeline.prompt(transcript,ledger,recaps)
        t=monotonic()
        result=batch(nova,[('timeline',PRO,frames,3000,plan)],n)[0]
        missing=not result
        if missing:
            # Allow only validated literal directions from the existing transcript.
            # An empty fallback still fails in timeline.build. Never retry the plan.
            result={'steps':[]}
        base,claims,audit=timeline.build(result,transcript,frames,ledger,recaps)
        if missing:audit.append(['timeline','literal transcript fallback'])
        base=roles.apply(integrated.prepare(base,transcript,claims),transcript)
        timings['timeline']=round(monotonic()-t,3)
        raw=nova.report()
        raw.update(plan_audit=audit,recap_segments=recaps,speech_claims=[{k:y for k,y in c.items() if k!='source'} for c in claims])
        wants=[c for c in claims if c['kind']=='vague' or re.search('pinch|spoonful|चुटकी|చిటికెడు',c.get('quote',''))]
        focus=[s for s in base['steps'] if s['action_type']=='add' and not any(x.get('quantity_quote') for x in s.get('audio_evidence',[]))]
        links,extras=roles.search_links(base['steps'],focus,transcript,claims)
        windows=[] if missing else schedule(wants,roles.anchors(focus,transcript),duration)
        for center in extras:
            if missing or len(windows)>=3:break
            start=max(0,min(duration-3.2,center-1.55))
            if duration>=3.2 and all(abs(start-x)>=3 for x,_ in windows):
                windows.append((round(start,3),3.2))
        raw['search_links']=links
        t=monotonic()
        def decode(item):
            i,(start,length)=item
            try:return burst(video,root/str(i),start,length,i)
            except (subprocess.SubprocessError,ValueError,OSError):return []
        with ThreadPoolExecutor(max_workers=n) as pool:
            bursts=[g for g in pool.map(decode,enumerate(windows)) if len(g)==8]
        if len(bursts)!=len(windows):audit.append(['focus','incomplete decode'])
        timings['focused_decode']=round(monotonic()-t,3)
        t=monotonic()
        # Evaluate the same blind full-frame prompt on two model families.
        full=batch(nova,[('focus',m,g,360,PROMPT) for g in bursts for m in (v.MODEL,PRO)],n)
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
                        cropped=batch(nova,[('crop',m,zoom,360,PROMPT) for m in (v.MODEL,PRO)],n)
                        record['zoom']=cropped
                        match=unify([a,b],cropped,times)
                        if match:
                            a,b=match;record['mode']='motion+context'
                else:record['crop_skipped']='budget'
            pairs.append((a,b,times[0],times))
        timings['focus_wall']=round(monotonic()-t,3)
        r=soft_links(merge(base,raw,pairs),claims,bursts,first,idx,second)
        t=monotonic()
        r=integrated.finish(r)
        raw['state_review']=integrated.inspect(r,frames,nova,n)
        timings['state_review']=round(monotonic()-t,3)
        changes=[s['change_evidence'] for s in r['steps'] if s.get('change_evidence')]
        raw['visible_changes']=changes
        summary=r['evidence_summary']
        summary.update(visible_changes=len(changes),crop_checks=sum('zoom' in x for x in views),
                       displayed_cues=sum(bool(s.get('visual_cue')) for s in r['steps']),
                       remaining_timing_links=sum(bool(s.get('movement_candidate')) for s in r['steps']))
        r['engine_revision']='5.4.2'
        if audit or nova.budget_skipped or any(c.get('rejected_reason') for c in nova.calls):
            r['coverage_status']='partial_review'
        timings['fusion_total']=round(monotonic()-tick,3)
        timings['vision_request_sum']=round(sum(c.get('seconds',0) for c in nova.calls if not c.get('reused')),3)
        raw.update(nova.report())
        raw.update(engine_revision='5.4.2',workers=n,timing_seconds=timings,dense_windows=windows,
            quality=dict(r['evidence_summary'],steps=len(r['steps']),focus_windows=len(bursts),pro_checks=len(idx),
                         completed_pairs=len(pairs),readiness_cues=sum(bool(s.get('readiness_evidence')) for s in r['steps'])),
            views=views,focus_indices=idx,pair_audit=r['v34_audit'],focus_lite=first,focus_pro=second)
        save_raw(raw)
        return r

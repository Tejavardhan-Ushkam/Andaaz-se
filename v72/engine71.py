"""Single upload path for normal studio jobs and recorded-response replay."""
from collections import Counter
from pathlib import Path
import json,tempfile,time,re,os
import links71 as links,editor71 as editor,engine70 as old
from perception71 import *

def process(r,tr,d,frames,caps,book,events,claims):
    steps=r['steps']
    a=links.anchors(r,claims,tr,book[1])
    pairs=links.bind(a,events)
    links.attach(r,pairs)
    editor.finish(r,book[0],book[3])
    # Resolve step numbers after sorting or merging. Unattached intents retain null.
    for x in pairs:
        x['step']=next((i for i,s in enumerate(r['steps']) if any(q is x for q in s.get('transfer_evidence',[]))),None)
    return pairs

def states(steps,frames,runner):
    todo=[]
    for i,s in enumerate(steps):
        if not re.search(r'cook|knead|stir|mix|bake|fry|boil|simmer|roast|whisk|beat|reduce|thicken|brown|steam|heat|rise|rest|fold|grill',s['action_type'],re.I):continue
        stop=next((r['end_seconds'] for r in s.get('audio_evidence',[]) if re.search(r'\buntil\b|जब तक|मुलायम|गाढ़ा|हो जाए|అయ్యే వరకు',r['text'],re.I)),None)
        end=steps[i+1]['start'] if i+1<len(steps) else frames[-1].time
        lo,hi=(max(0,stop-60),min(end+2,stop+10)) if stop else (s['start']-1,end)
        g=[f for f in frames if lo<=f.time<=hi]
        if stop is not None and g:
            wanted=[stop-60,stop-20,stop,stop+10]
            g=sorted({f.id:f for f in [min(g,key=lambda f:abs(f.time-t)) for t in wanted]}.values(),key=lambda f:f.time)
        if len(g)>7:g=[g[round(j*(len(g)-1)/6)] for j in range(7)]
        if len(g)>=2:todo.append((i,g))
    todo.sort(key=lambda p:'until' not in steps[p[0]]['instruction'].lower())
    answers=runner.run([('state',PRO,g,STATE) for _,g in todo])
    return [dict(step=i+1,valid=editor.promote(steps[i],d,g),raw=d) for (i,g),d in zip(todo,answers)]

def generate_recipe(transcript,video,save_raw,client=None,cache=None,save_cache=None,panel_size=None):
    tick=time.monotonic();length=float(transcript['duration'])
    if not 0<length<=300:raise ValueError('Video duration out of range')
    runner=Runner(save_raw,client,cache,save_cache)
    book=editor.inventory(transcript)
    with tempfile.TemporaryDirectory(prefix='andaaz71-') as tmp:
        root=Path(tmp)
        frames=[old.stamp(f) for f in v.extract_frames(video,root/'scan',interval=max(.62,length/64),edge=320)]
        selected=Path(__file__).with_name('batch72.txt')
        size=panel_size or (int(selected.read_text()) if selected.exists() else 8)
        caps=caption_stream(runner,frames,size if size in (4,8,12) else 8)
        covered=caps;caps=distinct(covered)
        d=editor.compose(transcript,caps,*book[:3],runner)
        r,claims,audit=editor.build(d,transcript,frames,caps,book)
        anchors=links.anchors(r,claims,transcript,book[1])
        events,controls=links.inspect(video,root,frames,caps,runner,anchors,d,length)
        pairs=process(r,transcript,d,frames,caps,book,events,claims)
        reviews=states(r['steps'],frames,runner)
        from wording72 import annotate
        annotate(r)
        raw=runner.nova.report()
        counts=Counter(c['status'] for c in raw['calls'])
        unresolved=r['unplaced_evidence']
        items=[x['name'] for x in r['ingredients'] if not x.get('audio_evidence')]
        q=dict(steps=len(r['steps']),sampled=len(frames),distinct_captions=len(caps),caption_frames=len(covered),caption_coverage=round(len(covered)/len(frames),4),
               placeholder_rows=sum(m['placeholders'] for m in runner.metrics),retained_placeholders=sum(leak(c['caption']) for c in caps),
               parsed=counts['parsed'],partial=counts['partial'],rejected=counts['rejected'],transfer_intents=len(pairs),
               unplaced_intents=sum(x['step'] is None for x in pairs),supported=sum(x['status']=='supported' for x in pairs),
               probable=sum(x['status']=='probable' for x in pairs),speech_only=sum(x['status']=='speech_only' for x in pairs),
               visual_candidates=sum(x['valid'] for x in events),spoken_quantities=len(book[0]),placed_amounts=len(book[0])-len(unresolved),
               unplaced_amounts=len(unresolved),held_mentions=len(book[3]),ingredients_without_speech_refs=items,
               readiness_cues=sum(x['valid'] for x in reviews),human_cue_usefulness=None,
               displayed_cues=sum(bool(s.get('visual_cue')) for s in r['steps']),
               new_amount_hints=sum(x.get('quantity_source')=='visual_estimate' for x in r['ingredients']))
        r.update(engine_revision='7.2',evidence_summary=q)
        if unresolved or q['unplaced_intents'] or q['rejected'] or raw['budget_skipped'] or len(covered)<len(frames):r['coverage_status']='partial_review'
        raw.update(engine_revision='7.2',quality=q,workers=runner.n,plan_audit=audit,captions=covered,caption_batches=runner.metrics,
                   top_captions=Counter(x['caption'] for x in caps).most_common(20),transfer_candidates=events,controls=controls,
                   pair_audit=pairs,recap_segments=book[1],state_review=reviews,unplaced_evidence=unresolved,
                   timing_seconds={'fusion_total':round(time.monotonic()-tick,3)})
        save_raw(raw)
        return r

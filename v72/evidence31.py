"""Reconcile the immutable V3 model log with the final public recipe."""
import copy,json,re
from collections import Counter
from pathlib import Path
from v2_engine import Frame,parse_model_json,generate_recipe as original
from v27_evidence import validate_states,validate_transfer,STATES
from recipe_style import natural_cue

def reconcile(recipe,raw):
    r=copy.deepcopy(recipe)
    if r.get('engine_revision')=='3.1':return r
    steps=r['steps']; audit=[];states=[];moves=[]
    def log(what,why,t=None):
        audit.append(dict(observation=what,decision=why,time=t))
    for call in raw['calls']:
        if call['stage']!='visual' or call.get('stopReason')!='end_turn':continue
        try:data=parse_model_json(call['text'],'visual')
        except (ValueError,TypeError):continue
        frames=[Frame(f['id'],f['time'],Path('.')) for f in call['frames']]
        times={f.id:f.time for f in frames}
        rows=list(data.get('states',[]))
        for e in data.get('events',[]):
            if isinstance(e,dict) and str(e.get('appearance')) in STATES:
                rows.append(dict(state=e['appearance'],object=e.get('object'),frames=e.get('frames')))
        for x in rows:
            if not isinstance(x,dict):continue
            label=str(x.get('state'));ids=x.get('frames')
            if not isinstance(ids,list) or not ids or any(type(i)!=int or i not in times for i in ids) or len(set(ids))!=len(ids):
                log(label,'bad frames');continue
            if len(ids)>3:
                # Broad labels don't establish a change or exact time.
                log(label,'overbroad state');continue
            valid=validate_states([x],frames)
            if not valid:log(label,'unsupported state');continue
            states+=valid
        for x in data.get('transfers',[]):
            if not isinstance(x,dict):continue
            label=str(x.get('kind'));ids=x.get('frames')
            if not isinstance(ids,list) or any(type(i)!=int or i not in times for i in ids) or len(set(ids))!=len(ids):
                log(label,'bad frames');continue
            if x.get('utensil')=='fingers' and 'spoon' in label:
                log(label,'tool conflict');continue
            g=validate_transfer(x,frames)
            if g and g['end']-g['start']<=4:
                moves.append((g['anchor_time'],label,g['utensil'],False));continue
            # Wide dense responses can support timing only. Never repair a quantity.
            h=x.get('held_frame');t=x.get('release_frame');a=x.get('after_frame')
            if (len(ids)>4 and all(type(i)==int and i in ids for i in (h,t))
                and 0<times[t]-times[h]<=4.25 and min(ids)>=1001 and
                (a is None or type(a)==int and a in ids and times[a]>=times[t])
                and x.get('material_visible') is True and x.get('transfer_visible') is True
                and x.get('utensil') in ('spoon','container','bowl') and ('spoon' in label or label=='pour')):
                moves.append((times[t],label,x['utensil'],True))
            else:log(label,'missing, inconsistent or sparse transfer roles')
    used=set()
    priority={'smooth dough':9,'rough dough':7,'dough holds shape':9,'golden brown surface':9,'wilted shreds':9,'mixture coats utensil':0,'thick mixture':2}
    for state in sorted(states,key=lambda q:-priority.get(q['state'],5)):
        label=state['state'];obj=state['object'];t=state['end']
        if label=='mixture coats utensil' or (obj=='dough' and label not in ('smooth dough','rough dough','dough holds shape')):
            log(label,'weak or mismatched descriptor',t);continue
        actions={'dough':{'knead','mix'},'food pieces':{'cook','fry','turn'},'mixture':{'cook','mix','heat'},'vegetables':{'cook','mix','fry'},'liquid':{'heat','cook','fry'},'batter':{'mix','cook'}}.get(obj,set())
        choices=[]
        for i,s in enumerate(steps):
            if s.get('action_type') not in actions or not s.get('visual_frames'):continue
            if not s['start']-.1<=t<=s['end']+.1:continue
            if obj=='mixture' and re.search(r'flour|dough',s['instruction'],re.I):continue
            choices.append(i)
        if len(choices)!=1:log(label,'no unique compatible visible step',t);continue
        i=choices[0];s=steps[i]
        if i in used or s.get('readiness_evidence'):log(label,'already represented',t);continue
        refs=[dict(frame_id=f.id,timestamp_seconds=f.time,observation=state['cue']) for f in state['frames']]
        s['readiness_evidence']=[dict(state=label,object=obj,status='observed_state',frames=refs)]
        s['visual_cue']=natural_cue(state['cue'])
        s['watch_from']=max(0,t-1.7)
        known={f['frame_id'] for f in s['visual_frames']}
        s['visual_frames']=sorted(s['visual_frames']+[f for f in refs if f['frame_id'] not in known],key=lambda x:x['timestamp_seconds'])
        used.add(i);log(label,'state attached',t)
    candidates=[]
    for t,label,tool,weak in moves:
        nearby=[]
        for c in raw.get('speech_claims',[]):
            if c.get('action_type')!='add' or not c.get('ingredient'):continue
            if abs(t-c['time'])<=2.75:nearby.append(c)
        if len(nearby)!=1:log(label,'ambiguous or missing ingredient',t);continue
        c=nearby[0]
        if c.get('time_quality')=='long_segment' and c.get('quantity_confidence')!='confirm':
            log(label,'unlocalized speech',t);continue
        hits=[s for s in steps if s.get('action_type')=='add' and s['start']-1.25<=t<=s['end']+2.0 and
              any(a.get('claim_key',a.get('id'))==c.get('claim_key',c.get('id')) for a in s.get('audio_evidence',[]))]
        if len(hits)!=1 or hits[0].get('gesture'):log(label,'already matched or no unique spoken step',t);continue
        candidates.append((hits[0],t,label,tool,weak))
    for s,t,label,tool,weak in candidates:
        if sum(x[0] is s for x in candidates)!=1:log(label,'multiple possible movements',t);continue
        s['movement_candidate']={'time':t,'tool':tool,'timing_only':True,'broad_frames':weak}
        s['watch_from']=max(0,t-1.7)
        log(label,'playback link only',t)
    for s in steps:
        txt=s['instruction']
        if re.search(r'add a little more flame',txt,re.I):
            s['instruction']='Turn up the heat slightly.' if 'slightly cooked' not in txt else 'Once partially cooked, turn up the heat slightly.'
        elif re.search(r'Increase the flame a bit so that we can quickly remove',txt,re.I):
            s['instruction']='Turn up the heat slightly before taking them out.'
    r['engine_revision']='3.1'
    r['evidence_audit']=audit
    r['evidence_summary']=dict(decisions=dict(Counter(x['decision'] for x in audit)),displayed_cues=sum(bool(s.get('visual_cue')) for s in steps),
        states=sum(any(y['status']=='observed_state' for y in s.get('readiness_evidence',[])) for s in steps),
        transitions=sum(any(y['status']=='observed_before_transition' for y in s.get('readiness_evidence',[])) for s in steps),
        timing_links=sum(bool(s.get('movement_candidate')) for s in steps),
        estimates=sum(bool((s.get('gesture') or {}).get('quantity_estimate')) for s in steps))
    return r


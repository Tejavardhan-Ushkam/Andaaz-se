"""Visible changes are descriptive, not claims of food safety or a calibrated dose."""
import re
from v2_engine import visual_ref
import v27_evidence as ev

EXTRA = """
Prioritize changes during one uninterrupted cooking action. If texture or color changes, use two separate states entries with disjoint IDs for earlier and later views of the same food. Include those IDs in the corresponding event. Split the event at a cut or change of vessel. Only cite frames actually showing the state. If the food looks unchanged, report just its state. Never infer an endpoint from the next action."""
# Only compare states with a meaningful visible relationship.
CHANGES={
 ('rough dough','smooth dough'):({'dough'},'The uneven surface of the dough becomes smooth.'),
 ('rough dough','dough holds shape'):({'dough'},'The dough comes together into a ball.'),
 ('loose mixture','thick mixture'):({'mixture','batter'},'The mixture goes from runny to thick.' ),
 ('loose mixture','mixture coats utensil'):({'mixture','batter'},'The mixture starts to coat the utensil.'),
 ('loose mixture','mixture leaves a trail'):({'mixture','batter'},'Look for a brief trail as you stir.'),
 ('thick mixture','mixture pulls from sides'):({'mixture'},'The thick mixture starts to pull away from the sides.'),
 ('bubbling liquid','little free liquid'):({'liquid','mixture','vegetables'},'The liquid bubbles down until very little remains.'),
 ('bright orange shreds','wilted shreds'):({'vegetables','mixture'},'The bright orange shreds begin to wilt.'),
 ('bright orange shreds','shreds clumped together'):({'vegetables','mixture'},'The shreds start to cling together.'),
 ('surface darkening','golden brown surface'):({'food pieces','vegetables'},'The surface turns golden brown.'),
 ('food pieces touching','food pieces separated'):({'food pieces'},'The pieces begin to separate.'),
}
PROCESS={'knead','mix','fry','cook','heat','turn'}
def attach(recipe,events,states):
    """Require two ordered, explicit observations inside one identified event."""
    changes=[]
    for e in events:
        if e['action_type'] not in PROCESS or e['container']=='unknown':continue
        ids={f.id for f in e['frames']}
        rows=sorted([x for x in states if x['object']==e['object'] and
                     {f.id for f in x['frames']} <= ids],key=lambda x:x['end'])
        for a,b in zip(rows,rows[1:]):
            rule=CHANGES.get((a['state'],b['state']))
            if not rule or e['object'] not in rule[0] or not .3<=b['start']-a['end']<=40:continue
            if any(x is not e and x['start']<=b['end'] and x['end']>=a['start'] and
                   (x['action_type'] in ('add','remove','serve') or x['container']!=e['container']) for x in events):continue
            if any(x not in (a,b) and x['end']>=a['start'] and x['start']<=b['end'] and
                   x['state'] not in (a['state'],b['state']) for x in rows):continue
            hits=[s for s in recipe['steps'] if s.get('action_type')==e['action_type'] and
                  ids.intersection(s.get('support_frame_ids') or [f.get('frame_id') for f in s.get('visual_frames',[])])
                  and s['start']<=a['end'] and b['start']<=s['end']]
            if len(hits)!=1:continue
            s=hits[0]
            if s.get('change_evidence') or s.get('gesture_review'):continue
            if any(x.get('state') not in (a['state'],b['state']) for x in s.get('readiness_evidence',[])):continue
            cue=rule[1].replace(' as you stir','') if e['action_type']!='mix' else rule[1]
            refs=[dict(status='observed_state',state=x['state'],object=x['object'],
                       frames=[visual_ref(f,x['cue']) for f in x['frames']]) for x in (a,b)]
            s['change_evidence']=refs
            s['readiness_evidence']=refs
            s['visual_cue']=cue
            s['watch_from']=round(max(0,a['end']-.7),3)
            changes.append(dict(before=a['state'],after=b['state'],start=a['end'],end=b['start'],cue=cue))
    return changes

def zoom_needed(a,b,track,claims,times):
    if track and track.get('portion'):return False
    if any(x.get('portion_candidate') for x in (a,b)):return True
    if not all(x.get('tool')=='spoon' and x.get('action') in ('pour','tip','drop') for x in (a,b)):return False
    if not any(x.get('decision')=='candidate' for x in (a,b)):return False
    nearby=[c for c in claims if c.get('action_type')=='add' and c.get('ingredient') and times[0]-.4<=c['time']<=times[-1]+.4]
    return len(nearby)==1 and nearby[0].get('kind')=='vague'

def edit(r):
    for s in r['steps']:
        old=s['instruction']
        t=re.sub(r'^Mix the mixture in the (bowl|pan)\.$',r'Stir the mixture in the \1.',old)
        t=re.sub(r'^Mix the ingredients together in the bowl\.', 'Stir everything together in the bowl.',t)
        t=re.sub(r'^(?:We will |Now )?(?:add a little more flame|increase the flame a bit)\.$','Turn up the heat slightly.',t,flags=re.I)
        t=re.sub(r'\bwe will add a little more flame\b','turn up the heat slightly',t,flags=re.I)
        if t!=old:
            s.setdefault('original_instruction',old)
            s['instruction']=t
        if s.get('visual_cue')=='Watch the tilt of the bowl.':
            s['visual_cue']='Watch how far the cook tips the bowl.'
    known={x['name'].lower() for x in r.get('ingredients',[]) if x.get('amount') and
           x.get('quantity_source')=='speech' and x.get('quantity_confidence')=='supported'}
    questions=[]
    for q in r.get('questions',[]):
        m=re.fullmatch('How much (.+?) is needed in total[?]',q,re.I)
        if m and m[1].lower() in known:continue
        if m:q='How much '+m[1]+' did you use altogether?'
        if q not in questions:questions.append(q)
    r['questions']=questions
    return r

def dedupe(r):
    """Collapse only repeated directions from the same transcript evidence."""
    out=[]
    for s in r['steps']:
        prev=out[-1] if out else None
        if (prev and s.get('action_type') in ('mix','knead','heat','cook','check') and
            prev.get('action_type')==s['action_type'] and prev['instruction']==s['instruction'] and
            s.get('audio_evidence') and prev.get('audio_evidence')==s['audio_evidence'] and
            s['start']<=prev['end']+1 and
            not any(s.get(k) for k in ('visual_frames','visual_cue','gesture_review','gesture','readiness_evidence','movement_candidate'))):
            prev.setdefault('duplicate_notes',[]).append(s)
            prev['end']=max(prev['end'],s['end'])
        else:out.append(s)
    r['steps']=out
    return r

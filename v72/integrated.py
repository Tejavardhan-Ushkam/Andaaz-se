"""Shared production path for speech, motion and cooking-state evidence."""
import re
import cook, spoken37, refine42, v27_evidence as ev, v2_engine as v
from finish36 import clean,polish
from engine42 import condense,batch,Replay
from measures import amount
ALIASES={'stir':'mix','stirring':'mix','stir-fry':'fry','stirfry':'fry','saute':'fry',
         'sauté':'fry','simmer':'cook','reduce':'cook','boil':'heat','whisk':'mix','fold':'mix'}
def action(s):
    key=s['action_type']
    return ALIASES.get(key,key)

def prepare(base,tr,claims):
    # Keep spoken quantities tied to their original text and avoid turning
    # the new spoken advice into another addition.
    for s in base['steps']:
        if s['action_type'] in ('stir','whisk','fold'):s['action_type']='mix'
        keys={a.get('claim_key') for a in s.get('audio_evidence',[])}
        for c in claims:
            if not c.get('claim_key') or c['claim_key'] not in keys:continue
            if 'Adjust the chili to your preferred spiciness.' in c.get('meaning','') and 'to taste' not in s['instruction']:
                s['instruction']+=' Adjust to taste.'
    r=refine42.dedupe(refine42.edit(spoken37.finish(clean(base),tr,claims)))
    # Missing ingredient mentions remain separate from instructions. Do not
    # promote optional ingredients or guesses about the identity of a pour.
    found,_=cook.recover(tr)
    known={i['name'] for i in r['ingredients']}
    mentions=[]
    for k,item in found.items():
        if item['name'] in known or k in known:continue
        ref=item['audio_evidence'][0]
        if re.search(r"\b(if|or|instead|could|might|optional|rather|unless|without|not|never|skip|omit)\b|अगर|बिना|వద్దు",ref['text'],re.I):continue
        if not v.reliable(tr['segments'][ref['id']-1]):continue
        if k=='oil' and v.contains_phrase(ref['text'],'olive oil'):
            item['name']='olive oil'
            if item['name'] in known:continue
        if re.match(r'^\s*(?:of |add |pour |use )?'+re.escape(item['name'])+r'(?=[.!?,]|$)',ref['text'],re.I):
            r['ingredients'].append(item)
            known.add(item['name'])
        else:mentions.append(item)
    r['spoken_mentions']=mentions
    return r

def windows(r,frames):
    # Reuse decoded frames. No extra video seek. Prioritize a state before
    # the next addition and never span an unrelated step in a request.
    candidates=[]
    for i,s in enumerate(r['steps']):
        if action(s) not in refine42.PROCESS or s.get('change_evidence') or s.get('gesture_review'):continue
        ids={f['frame_id'] for f in s.get('visual_frames',[])}
        group=[f for f in frames if f.id in ids]
        if len(group)<2:continue
        soon=i+1<len(r['steps']) and r['steps'][i+1]['action_type'] in ('add','remove','serve')
        if len(group)>8:group=[group[round(j*(len(group)-1)/7)] for j in range(8)]
        candidates.append(((not soon,bool(s.get('visual_cue')),-len(group),i),i,group))
    return [(i,g) for _,i,g in sorted(candidates)[:2]]

def attach(recipe,index,frames,data):
    step=recipe['steps'][index]
    if not isinstance(data,dict) or not isinstance(data.get('events'),list):return 'no usable response'
    try:
        # Missing appearance must not invalidate an otherwise supported action.
        rows=[{'appearance':'unknown',**x} for x in data['events'] if isinstance(x,dict)]
        events,_,_=ev.observe_batch(frames,Replay(dict(data,events=rows)))
        states=ev.validate_states(data.get('states'),frames)
    except (ValueError,KeyError,TypeError,AttributeError,IndexError):return 'invalid observation'
    candidates=[e for e in events if e['action_type']==action(step) and e['container']!='unknown' and e['object']!='unknown']
    if not candidates and step['action_type'] in ('stirfry','stir-fry','sauté','saute'):
        # Stirring can accompany frying. Never infer heat from stirring alone.
        candidates=[x for x in events if x['action_type']=='mix' and x['container']=='pan' and x['object']!='unknown']
    if not candidates:return 'no compatible process'
    if len(candidates)>1:return 'multiple possible processes'
    e=candidates[0]
    if any(x is not e and x['start']<=e['end'] and x['end']>=e['start'] and
           (x['container']!=e['container'] or x['action_type'] in ('add','remove','serve')) for x in events):return 'overlapping action'
    if any(s is not step and s['action_type'] in ('add','remove','serve') and e['start']<s['start']<e['end'] for s in recipe['steps']):return 'intervening step'
    ids={f.id for f in e['frames']}
    matches=[s for s in states if s['object']==e['object'] and all(f.id in ids for f in s['frames'])]
    if not matches:
        if any(isinstance(x,dict) and isinstance(x.get('frames'),list) and len(x['frames'])>3 for x in (data.get('states') or [])):return 'state spans too many frames'
        return 'no matching state'
    if step.get('visual_cue') and not any(x['cue']==step['visual_cue'] for x in matches):return 'existing cue retained'
    proxy=dict(step,action_type=e['action_type'])
    if refine42.attach({'steps':[proxy]},events,matches):
        step.update({k:proxy[k] for k in ('visual_cue','readiness_evidence','change_evidence','watch_from')})
        return 'transition'
    if len({x['state'] for x in matches})!=1 or step.get('visual_cue'):return 'ambiguous or redundant state'
    state=matches[-1]
    if len(state['frames'])<2:return 'single frame'
    if 'dough' in state['state'] and e['object']!='dough':return 'incompatible object'
    step['visual_cue']=state['cue']
    step['readiness_evidence']=[dict(status='observed_state',state=state['state'],object=state['object'],
        frames=[v.visual_ref(f,state['cue']) for f in state['frames']])]
    return 'state'

def inspect(r,frames,nova,n):
    selected=windows(r,frames)
    prompt=ev.visual_prompt(False,False).split('TRANSFERS:')[0]+refine42.EXTRA+' Return transfers as []. Include appearance=unknown when unsure. Each state must refer to the same object as its event. Use only 1 to 3 actual frame IDs per state, never the entire range. Do not confuse the spatula clearing the pan with a thickening mixture leaving a trail.'
    jobs=[('visual',v.MODEL,g,900,prompt) for i,g in selected]
    results=batch(nova,jobs,n)
    return [dict(step=i+1,frames=[f.id for f in g],status=attach(r,i,g,row)) for (i,g),row in zip(selected,results)]

def finish(r):
    # Keep distinct gesture and speech references intact when condensing.
    old=list(r['steps'])
    r=polish(condense(refine42.edit(r)))
    for entry in r.get('v34_audit',[]):
        if 'step' in entry:
            ref=old[entry['step']-1]
            entry['step']=next(i for i,s in enumerate(r['steps'],1) if s is ref)
    return r

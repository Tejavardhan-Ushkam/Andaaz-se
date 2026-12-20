"""Preserve underlying observations, present short cooking directions."""
import re,copy

def review_indices(rows,groups,claims):
    order=[]
    for i,(r,g) in enumerate(zip(rows,groups)):
        if not r:continue
        if r.get('decision')=='candidate':order.append((0,i));continue
        if r.get('action') not in ('pour','tip','pinch','drop','scoop') or r.get('tool') not in ('bowl','spoon','fingers'):continue
        adds=[c for c in claims if c.get('action_type')=='add' and c.get('ingredient') and g[0].time-.4<=c['time']<=g[-1].time+.4]
        if len(adds)==1:order.append((1 if adds[0].get('kind')=='vague' else 2,i))
    # Up to three strong candidates, plus at most two incomplete ones within the same ceiling.
    return [i for rank,i in sorted(order) if rank==0]+[i for rank,i in sorted(order) if rank>0][:max(0,min(2,3-sum(rank==0 for rank,i in order)))]

def clean(recipe):
    r=copy.deepcopy(recipe);out=[];notes=[]
    for s in r['steps']:
        original=s['instruction']
        t=re.sub(r'^(?:look|see|as you can see)[, ]+','',original.strip(),flags=re.I)
        a=t.lower().rstrip('.! ')
        protected=any(s.get(k) for k in ('gesture','readiness_evidence','gesture_review','visual_cue'))
        if not protected and (re.fullmatch(r'(?:we|you) (?:need|have) to do (?:this|it) (?:well|properly|like this)',a) or
            (out and re.fullmatch(r'(?:make the dough|the dough (?:was made|is ready)|the dish is ready)',a) and any(x.get('action_type')=='knead' for x in out))):
            notes.append(s);continue
        if not protected and out and re.fullmatch(r'(?:it|everything|the mixture|the dough) is (?:mixing well(?: among itself)?|coming together)(?: now)?',a):
            out[-1].setdefault('process_notes',[]).append(s)
            if 'coming together' in a:out[-1]['comes_together']=True
            continue
        m=re.fullmatch(r'(?:we will |we are going to |now )?(?:take|add|pour) a little (?:more )?([a-z]+(?: powder)?)(?: with one hand)?(?: and add it)?',a)
        if m:
            name=m[1]
            t='Add a little '+('more ' if 'more ' in a else '')+name+'.'
            s['action_type']='add'
        elif re.fullmatch(r'we will (?:knead|stir|mix|fold|add|pour|fry|remove) .+',a):
            t=t[8:]
        if t:s['instruction']=t[0].upper()+t[1:]
        if s['instruction']!=original:s['original_instruction']=original
        if s.get('visual_cue')=='Watch how the cook tilts the bowl.':
            s['visual_cue']='The cook tips the bowl as they add the water.' if 'water' in a and s.get('gesture_review') else 'Watch the tilt of the bowl.'
        out.append(s)
    if not out:return r
    r['steps']=out;r['editorial_notes']=notes
    return r

def polish(r):
    for s in r['steps']:
        if s.get('comes_together') or any(x.get('comes_together') for x in s.get('repeat_steps',[])):
            if re.fullmatch(r'Add (?:the water a little at a time|a little (?:more )?water)\.',s['instruction'],re.I):
                s['instruction']='Add water a little at a time as the mixture comes together.'
        if s.get('repeat_steps'):
            s['replay_times']=[x.get('watch_from',x['start']) for x in [s]+s['repeat_steps']]
    return r

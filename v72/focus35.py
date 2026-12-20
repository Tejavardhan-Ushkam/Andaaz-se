import copy,json,re
from collections import Counter
PROMPT="""Compare the eight images chronologically. Ignore writing. Do not guess ingredients. First locate the moving carrier, then track its destination. The first delivery takes priority over later mixing, even if it starts at frame 1. A second hand may mix simultaneously. A hand gripping a round cup is carrying a bowl. Bare fingers releasing a lump over hot liquid are dropping a piece, not kneading or pinching powder. Kneading requires pressing and folding the same mass. Taking material from storage does not prove delivery. A tilt without visible transfer is just a tilt. Give only this JSON object with one value per key:
{"tool":"spoon|fingers|bowl|other|unknown","target":"pan|mixing_bowl|storage|other|unknown","action":"drop|pour|pinch|tip|scoop|knead|mix|unknown","before":null,"release":null,"after":null,"change":"falling|stream|new_piece|emptied|none","portion":"pinch|half|level|heaped|unknown","state":"cohesive|smooth|crumbly|unknown","evidence":"short description of change from early to late frames"}
Use integer frame numbers 1-8 for loaded carrier, release into destination and aftermath, null if unseen. A new piece must be absent earlier and present later IN the receiving vessel. Use none for mixing, kneading or scooping. Estimate spoon fill only if the loaded spoon and rim are clear before tipping. Pinch requires a tiny amount of loose material between fingertips. Unknown is valid."""
def assess(r):
    tool,act,dest,change=[r.get(k) for k in ('tool','action','target','change')]
    ids=[r.get(k) for k in ('before','release','after')]
    if act in ('knead','mix','scoop'):
        return ('review contradictory change' if change!='none' or ids[1]!=None else 'no delivery'),None
    if dest not in ('pan','mixing_bowl'):return 'unclear destination',None
    if not all(type(i)==int and 1<=i<=8 for i in ids) or not ids[0]<ids[1]<ids[2]:return 'missing ordered phases',None
    rules={'spoon':('pour','tip','drop'),'bowl':('tip','pour','drop'),'fingers':('pinch','drop')}
    if act not in rules.get(tool,()):return 'tool conflict',None
    if change not in ('falling','stream','new_piece','emptied'):return 'no visible change',None
    if tool=='fingers' and change not in ('falling','new_piece'):return 'hand conflict',None
    p=r.get('portion')
    if tool=='spoon' and p in ('half','level','heaped'):return 'candidate',p
    if act=='pinch' and change=='falling' and p=='pinch':return 'candidate',p
    return 'candidate',None
def parse(rec):
    if rec.get('stopReason')!='end_turn':return {'decision':'incomplete'}
    try:
        raw=''.join(c.get('text','') for c in rec['output']['message']['content'])
        r=json.loads(re.sub(r'^\x60{3}(?:json)?\s*|\s*\x60{3}$','',raw.strip(),flags=re.I))
        if not isinstance(r,dict):raise ValueError()
        verdict,portion=assess(r)
        return dict(decision=verdict,portion_candidate=portion,tool=r.get('tool'),action=r.get('action'),target=r.get('target'),change=r.get('change'),frames=[r.get(k) for k in ('before','release','after')],state=r.get('state'),evidence=str(r.get('evidence',''))[:150])
    except (TypeError,ValueError,KeyError):return {'decision':'malformed'}
def key(a):
    return a.get('claim_key') or a.get('id')

def pair(a,b,t,fps):
    if a.get('tool')=='spoon' and (a.get('handle_visible') is False or b.get('handle_visible') is False):return 'unverified utensil',None
    def family(r):
        return 'delivery' if r['action'] in ('pour','drop','tip','pinch') else r['action']
    if a.get('tool') not in ('spoon','fingers','bowl','bottle') or a.get('target') not in ('pan','mixing_bowl'):
        return 'unclear',None
    if any(a.get(k)!=b.get(k) for k in ('target','tool')) or family(a)!=family(b):
        return 'conflict',None
    if family(a)!='delivery':return 'non-transfer',None
    if a['action']!=b['action'] and ('pinch' in (a['action'],b['action']) or a['tool']!='spoon'):
        return 'action disagreement',None
    def valid(x):
        f=x.get('frames')
        return x.get('decision')=='candidate' and isinstance(f,list) and len(f)==3 and all(type(i)==int and 1<=i<=8 for i in f) and f[0]<f[1]<f[2]
    if not all(valid(x) for x in (a,b)):
        # A second model can localize a visible tilt. A single model never sets fill.
        if (valid(b) and a['tool'] in ('spoon','bowl') and a['action']==b['action']
                and a['action'] in ('tip','pour','drop') and a.get('decision')=='missing ordered phases'):
            point=fps[b['frames'][1]-1]
            return 'partial',dict(tool=a['tool'],target=a['target'],time=point,portion=None,
                start=t,frames=[a.get('frames'),b['frames']],frame_times=fps,partial=True)
        return 'incomplete phases',None
    release=[fps[x['frames'][1]-1] if isinstance(fps,list) else t+(x['frames'][1]-1)/fps for x in (a,b)]
    if abs(release[0]-release[1])>.8:return 'timing conflict',None
    p=a.get('portion_candidate')
    if p!=b.get('portion_candidate') or p not in {'spoon':('half','level','heaped'),'fingers':('pinch',)}.get(a['tool'],()):p=None
    return 'candidate',dict(tool=a['tool'],target=a['target'],release_times=release,time=sum(release)/2,
        start=t,portion=p,frames=[a['frames'],b['frames']],frame_times=fps)

def merge(recipe,raw,pairs):
    r=copy.deepcopy(recipe);steps=r['steps'];report=[];pending=[]
    for a,b,t,fps in pairs:
        reason,g=pair(a,b,t,fps)
        log=dict(start=t,status=reason);report.append(log)
        if not g:continue
        if a.get('context_frames'):
            log['views']='motion+context'
            g['context_frames']=a['context_frames']
        at=g['time']
        near=[c for c in raw['speech_claims'] if c.get('action_type')=='add' and c.get('ingredient') and abs(c['time']-at)<=2.5]
        if len(near)>1:log['status']='multiple nearby additions';continue
        c=near[0] if near else None
        if g.get('partial') and not c:log['status']='missing named speech';continue
        if c:
            hits=[i for i,s in enumerate(steps) if s.get('action_type')=='add' and abs(s['start']-at)<=3 and
                any(key(x)==key(c) and key(c)!=None for x in s.get('audio_evidence',[]))]
        else:
            hits=[i for i,s in enumerate(steps) if s.get('action_type')=='add' and not s.get('audio_evidence') and
                abs(s['start']-at)<=3 and (g['target']=='pan' and re.search(r'\b(pan|wok|oil|skillet)\b',s['instruction'],re.I) or g['target']=='mixing_bowl' and 'bowl' in s['instruction'].lower())]
        if not c and not g.get('partial'):
            import roles
            fallback=roles.linked_step(raw.get('search_links',[]),steps,at,g['target'])
            if fallback is None and not hits:
                possible=[x for x in raw.get('search_links',[]) if x['source']=='timeline frame' and abs(x['time']-at)<=2]
                if len(possible)==1 and not any(x['action_type']=='add' and abs(x['start']-at)<=3 for x in steps):
                    idx=possible[0]['index']
                    if not re.search(r'\b(pan|bowl|wok|skillet|pot)\b',steps[idx]['instruction'],re.I):
                        log.update(status='delayed replay only',step=idx+1,watch=round(max(0,at-1.3),3))
                        continue
            if fallback is not None:
                if hits and hits!=[fallback]:log['status']='competing transfer';continue
                if not hits:
                    hits=[fallback]
                    g=dict(g,portion=None,timing_search=True)
        if len(hits)!=1:log['status']='no unique step';continue
        i=hits[0];s=steps[i]
        if s.get('gesture') or s.get('gesture_review'):log['status']='preserved existing evidence';continue
        if g.get('timing_search') and g['tool']=='fingers' and re.search(r'\b(oil|water|milk|pour|drizzle)\b',s['instruction'],re.I):
            log['status']='material conflict';continue
        if g['tool']=='fingers' and c and c['ingredient'].lower() in ('water','oil','milk'):
            log['status']='material conflict';continue
        if c and c.get("kind")=="explicit" and not g.get("portion") and g["tool"]=="spoon":
            log["status"]="spoken measure retained, unverified utensil omitted";continue
        pending.append((i,c,g,log))
    counts=Counter(x[0] for x in pending)
    for i,c,g,log in pending:
        if counts[i]!=1:log['status']='multiple possible transfers';continue
        s=steps[i];p=g['portion']
        desc={'spoon':'Watch the spoon tip over the pan.' if g['target']=='pan' else 'Watch the spoon tip over the bowl.',
              'bowl':'Watch how the cook tips the container.', 'bottle':'Watch the pour from the bottle.',
              'fingers':'Watch how the cook releases the portion.'}[g['tool']]
        if c and (c.get('ingredient') in ('batter','vadas') or p=='pinch' and c.get('ingredient') in ('water','milk','oil','ghee','juice')):p=None;g['portion']=None
        if p=='heaped':desc='The spoon looks heaped.'
        if p=='level':desc='The spoon looks level.'
        if p=='half':desc='The spoon looks about half full.'
        if p=='pinch':desc='The cook takes a pinch between their fingertips.'
        g['basis']='tool agreement, Pro timing only' if g.get('partial') else 'paired visual candidate';g['amount_hint']=None
        # Never override a spoken measure or infer a total from a single transfer.
        if c and c.get('kind')=='vague' and c.get('time_quality')=='word' and c.get('quantity_confidence')=='supported' and p:
            g['amount_hint']={'pinch':'a pinch','half':'about half a spoonful','heaped':'a heaped spoonful','level':'a level spoonful'}[p]
        if g['amount_hint']:
            desc='The portion looks like '+g['amount_hint']+'.'
            if re.search(r'^add a little (?:bit of )?(?:more )?'+re.escape(c['ingredient'])+r'\b',s['instruction'],re.I):
                s['instruction']=re.sub(r'\ba little (?:bit of )?(?:more )?',g['amount_hint']+' of ',s['instruction'],count=1,flags=re.I)
        if c:
            g['ingredient']=c['ingredient']
            g['claim_key']=key(c)
            if g['amount_hint'] and sum(x.get('ingredient')==c['ingredient'] and x.get('action_type')=='add' for x in raw['speech_claims'])==1:
                for item in r.get('ingredients',[]):
                    if item['name']==c['ingredient'] and item.get('quantity_source')!='separate_additions' and (not item.get('amount') or item.get('quantity_source')=='speech_vague') and not item.get('spoken_amount'):
                        item.update(amount=g['amount_hint'].capitalize(),quantity_source='visual_estimate',quantity_confidence='approximate',quantity_note='Estimated from the portion shown.')
        if g.get('context_frames'):g['basis']='motion crop with full-frame destination'
        s['gesture_review']=g
        s['watch_from']=round(max(0,g['time']-1.3),3)
        s['visual_cue']=' '.join(filter(None,[s.get('visual_cue'),desc]))
        s.pop('movement_candidate',None)
        log.update(status='speech-linked candidate' if c else 'visual candidate',step=i+1,cue=desc,watch=s['watch_from'])
    r['engine_revision']='3.4-preview'
    r['v34_audit']=report
    r['v31_summary']=r.pop('evidence_summary',{})
    r['evidence_summary']=dict(displayed_cues=sum(bool(s.get('visual_cue')) for s in steps),
        paired_candidates=sum('gesture_review' in s for s in steps),
        remaining_timing_links=sum('movement_candidate' in s for s in steps),
        new_amount_hints=sum(bool(s.get('gesture_review',{}).get('amount_hint')) for s in steps))
    return r


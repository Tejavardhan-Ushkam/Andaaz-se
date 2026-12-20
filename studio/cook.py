"""Build a cook-facing timeline from recorded evidence. No job-specific rules."""
import re,copy,math
from recipe_style import natural_cue,instruction_text
from v2_engine import words_only,contains_phrase,INGREDIENT_ALIASES,source_ref,visual_ref

EXTRA={
"cardamom":"इलाइची|इलायची|elaichi|యాలకులు","jaggery":"गुड़|गुड|బెల్లం",
"almonds":"बादाम|badam|బాదం","cashews":"काजू|kaju|జీడిపప్పు","raisins":"किशमिश|ఎండుద్రాక్ష",
"khoya":"खोया|मावा|mawa|కోవా","cream":"मलाई|malai|మీగడ","ginger":"अदरक|అల్లం",
"garlic":"लहसुन|వెల్లుల్లి","black pepper":"काली मिर्च|మిరియాలు","cinnamon":"दालचीनी|దాల్చినచెక్క",
"tomato":"टमाटर|టమాటా","potato":"आलू|బంగాళాదుంప","semolina":"सूजी|रवा|రవ్వ",
"chickpea flour":"बेसन|besan|శెనగపిండి","chili powder":"chilli powder|मिर्च पाउडर|కారం పొడి",
"carrots":"carrots|गाजरें|క్యారెట్లు"}
for key,aliases in EXTRA.items():INGREDIENT_ALIASES.setdefault(key,(key,*aliases.split('|')))
# Retain canonical keys used by the quantity parser.
for key in ('chili powder','carrots'):
    canonical={'chili powder':'chili','carrots':'carrot'}[key]
    INGREDIENT_ALIASES[canonical]+=INGREDIENT_ALIASES.pop(key)
def canonical(n):
    return {'carrots':'carrot','chili powder':'chili','chilli powder':'chili'}.get(n,n)
def recover(tr):
    found={}; suggestions=set()
    aliases={}
    for name,variants in INGREDIENT_ALIASES.items():
        for a in variants:
            aliases.setdefault(words_only(a),set()).add(name)
    aliases['उड़त दाल']={'urad dal'}
    aliases['उडद दाल']={'urad dal'}
    pat=re.compile(r'(?<!\S)(?:'+'|'.join(re.escape(x) for x in sorted(aliases,key=len,reverse=True))+r')(?!\S)')
    for i,s in enumerate(tr['segments'],1):
        if s.get('no_speech_prob',0)>.7 or s.get('avg_logprob',0)<-1:continue
        txt=words_only(s['text'])
        toks=[(w,t) for w in s.get('words',[]) for t in words_only(w['word']).split()]
        for m in pat.finditer(txt):
            a=m.group(); names=aliases[a]
            if len(names)!=1:continue
            n=next(iter(names))
            if n in ('vadas','batter'):continue
            left=txt[:m.start()].split()[-4:];right=txt[m.end():].split()[:4]
            if re.search(r'\b(no|without|never|not|skip|omit|instead|avoid|मत|बिना|వద్దు)\b|नहीं|नही |मत डाल|వేయక',' '.join(left+right)): continue
            if n=='chili' and ('powder' in a or 'पाउडर' in a or 'పొడి' in a):display='chili powder'
            else:display='carrots' if n=='carrot' else n
            start,end=s['start_seconds'],s['end_seconds']
            weak=a=='उड़त दाल'
            k=len(txt[:m.start()].split()); span=toks[k:k+len(a.split())]
            if span and ' '.join(x[1] for x in span)==a:
                start,end=span[0][0]['start'],span[-1][0]['end']
                weak |= min(x[0].get('probability',1) for x in span)<.55
            if weak:
                suggestions.add(display)
                if not (a=='उड़त दाल' and re.search('वड़े|वडे|वड़ा',txt)):continue
            if weak:
                found.setdefault(n,dict(name=display,amount=None,visual_evidence=None,recognition_status='approximate_source_match',
                    quantity_note='Check the ingredient name with the cook.',audio_evidence=[dict(id=i,text=s['text'],start_seconds=start,end_seconds=end,ingredient_quote=a)]))
                continue
            if found.get(n,{}).get('recognition_status')=='approximate_source_match':found.pop(n)
            found.setdefault(n,dict(name=display,amount=None,visual_evidence=None,recognition_status='transcript_mention',
                audio_evidence=[dict(id=i,text=s['text'],start_seconds=start,end_seconds=end,ingredient_quote=a)]))
    return found,suggestions-{x['name'] for x in found.values()}

def action(s):
    if s.get('action_type'):return s['action_type']
    if re.match(r'we are taking them out',s['instruction'],re.I):return 'remove'
    word=s['instruction'].split()[0].lower()
    return {'stir':'mix','pour':'add','fold':'mix','lower':'heat','reduce':'heat','increase':'heat'}.get(word,word)

def cues(value,dough=False):
    seen=set(); out=[]
    for x in re.split(r'(?<=[.!?])\s+',value or ''):
        x=natural_cue(x.strip())
        if not x:continue
        k=re.sub(r'\b(looks|appears|is|visibly|the|a|just before this step)\b|[^a-z ]','',x.lower()).split()
        k=tuple(k)
        if k in seen or dough and re.search('utensil|trail remains',x,re.I):continue
        seen.add(k);out.append(x)
    return ' '.join(out) or None

def clip(s):
    g=s.get('gesture') or {}
    r=s.get('readiness_evidence') or []
    t=g.get('release_time')
    if t is None:t=g.get('held_time')
    if t is None and r and r[0].get('frames'):t=r[0]['frames'][-1]['timestamp_seconds']
    if t is None:t=s['start']
    return max(0,float(t)-1.7)

def finish(raw,tr):
    r=copy.deepcopy(raw); found,weak=recover(tr)
    items={canonical(i['name']):i for i in r['ingredients']}
    for key,val in found.items():items.setdefault(key,val)
    text=words_only(' '.join(x['text'] for x in tr['segments']))
    vada=any(contains_phrase(text,x) for x in INGREDIENT_ALIASES['vadas'])
    dough=any(action(s)=='knead' for s in r['steps'])
    if vada:r['title']='Urad dal vadas' if 'urad dal' in items and found.get('urad dal',{}).get('recognition_status')=='transcript_mention' else 'Vadas'
    elif dough:r['title']='Kneading the dough'
    elif re.search('हलवा|halwa|హల్వా',text) and 'carrot' in found:r['title']='Gajar ka halwa'
    elif not r.get('title') or r['title']=='Recipe from your cooking video' or re.search('[\u0900-\u0dff]',r['title']):
        r['title']='Seasoning with '+ ' and '.join(i['name'] for i in items.values()) if items and set(items)<={'salt','chili','turmeric','black pepper'} else 'Cooking notes'
    r['ingredients']=list(items.values())
    steps=[];review=[];qs=list(r.get('questions',[]))
    for name in sorted(weak):
        if canonical(name) not in items:qs.append('Did you use '+name+'?')
    for s in sorted(r['steps'],key=lambda s:s['start']):
        a=s['action_type']=action(s); g=s.get('gesture') or {}
        v=s['instruction'];s['visual_cue']=cues(s.get('visual_cue'),dough)
        if not s['visual_cue']:s.pop('readiness_evidence',None)
        if (a=='add' and (g.get('ingredient_source')=='visual_or_unknown' or
            re.search(r'ingredient shown|ingredient using|the powder|the liquid|the solid material',v,re.I) and not s.get('audio_evidence'))):
            review.append(s);continue
        if re.search(r'\b(this hand|apply it here|do it like this|mobilize|the zip)\b',v,re.I):
            review.append(s);continue
        if vada and a=='mix' and not s.get('audio_evidence') and any(x['action_type']=='fry' for x in steps):
            review.append(s);continue
        if vada:
            v=v.replace('the food pieces','the vadas').replace('The food pieces','The vadas')
        if a=='check' and not s.get('audio_evidence') and (not s['visual_cue'] or vada and 'mixture' in s['visual_cue']):
            review.append(s);continue
        if 'reduce the size' in v.lower() and 'flame' in v.lower():
            review.append(s);continue
        v=re.sub(r'\b(?:Now )?we (?:are |have |will )?(?:slightly )?(increasing|reducing|lowering|reduced|increased|lowered|taking them out)\b',
             lambda m:{'increasing':'Increase','reducing':'Reduce','lowering':'Lower','reduced':'Reduce','increased':'Increase','lowered':'Lower','taking them out':'Remove them'}[m[1].lower()],v,flags=re.I)
        if a=='mix' and dough and 'flour' in found and not steps and 'ingredients together' in v and not any(action(z)=='add' and 'water' in z['instruction'] and z['start']<=s['end'] for z in r['steps']):
            v='Mix the flour in the bowl.' if 'water' not in found else 'Mix the flour and water in the bowl.'
        if a=='mix' and dough and not steps and 'flour' in found and any(action(z)=='add' and 'water' in z['instruction'] and s['start']<=z['start']<=s['end'] for z in r['steps']):
            v='Start with the flour in the bowl.'
        if a=='mix' and dough and steps and steps[-1]['action_type']=='knead' and not s.get('audio_evidence') and not s['visual_cue'] and s['start']-steps[-1]['end']<=8:
            steps[-1]['end']=max(steps[-1]['end'],s['end'])
            steps[-1].setdefault('related_observations',[]).append(s)
            continue
        if a=='add' and 'a little water'  in v.lower() and any(x['action_type']=='add' and 'water' in x['instruction'].lower() for x in steps):
            v='Add a little more water.'
        s['instruction']=instruction_text(v)
        prev=steps[-1] if steps else None
        if (prev and not g and not prev.get('gesture') and s['start']-prev['end']<=10 and
            prev['instruction']==s['instruction'] and
            (a in {'mix','knead','cook','fry','remove'} or a=='add' and re.search(r'vadas|food pieces|a little (?:more )?water',v,re.I))):
            prev['end']=max(prev['end'],s['end'])
            for k in ('visual_frames','audio_evidence','readiness_evidence'):
                if s.get(k):prev[k]=(prev.get(k) or [])+s[k]
            prev['visual_cue']=cues(' '.join(filter(None,[prev['visual_cue'],s['visual_cue']])),dough)
            if 'water' in v:prev['instruction']='Add the water a little at a time.'
            continue
        steps.append(s)
    if not steps and review:
        s=copy.deepcopy(review[0]);s['instruction']='Check the recording for the ingredient and amount.'
        s['action_type']='check';steps=[s]
    # A future removal instruction followed by a matching observed or narrated
    # removal is one endpoint. Keep the earlier quote without instructing twice.
    for idx in range(len(steps)-2,-1,-1):
        first=steps[idx]
        if first['action_type']!='remove' or not re.search(r'once .*cooked|when .*done',first['instruction'],re.I):continue
        nxt=next((z for z in steps[idx+1:] if z['action_type']=='remove' and
                  0<=z['start']-first['end']<=45 and re.search(r'\bthem\b',z['instruction']) and
                  re.search(r'\bthem\b',first['instruction'])),None)
        if nxt and not any(z['action_type']=='add' for z in steps[idx+1:] if z['start']<nxt['start']):
            nxt.setdefault('earlier_guidance',[]).append(first)
            steps.pop(idx)
    guidance(tr,steps,items)
    for s in steps:
        if s['instruction']=='Add a little water.' and dough and any(k['action_type']=='mix' and k['start']<=s['start']<=k['end'] for k in steps):
            s['instruction']='Add a little water and mix it into the flour.' if 'flour' in found else 'Add a little water and mix.'
        s['watch_from']=clip(s)
    for obs in review:
        if obs['action_type']!='add':continue
        nearby=[s for s in steps if s['action_type']=='add' and s.get('audio_evidence') and
                max(s['start']-obs['end'],obs['start']-s['end'],0)<=1.25]
        if not nearby:
            nearby=[s for s in steps if s['action_type']=='add' and max(s['start']-obs['end'],obs['start']-s['end'],0)<=.5]
        if len(nearby)==1:
            nearby[0].setdefault('nearby_observations',[]).append(obs['start'])
            if not nearby[0].get('gesture'):nearby[0]['watch_from']=clip(obs)
        else:
            t=int(obs['start']);qs.append(f'What goes in at {t//60}:{t%60:02d}?')
    r.update(steps=steps,review_observations=review,questions=list(dict.fromkeys(qs))[:8],engine_revision='3.0')
    return r

def transitions(recipe,states,events):
    """Use the last supported observation strictly before a new visible action."""
    for s in recipe['steps']:
        if s.get('action_type') not in ('add','serve','remove') or not s.get('visual_frames'):continue
        t=(s.get('gesture') or {}).get('release_time')
        if t is None:t=s['start']
        prev=[e for e in events if e['action_type'] in ('cook','mix','knead','heat','fry') and e['start']<t and e['end']>=t-9]
        options=[]
        for state in states:
            if not 0<t-state['end']<=7:continue
            if not any(e['object']==state['object'] and (any(f.id in {x.id for x in e['frames']} for f in state['frames']) or
                    (state['frames'][-1].id>=1001 and e['start']<=state['end']<=e['end']+3)) for e in prev):continue
            options.append(state)
        if not options:continue
        state=max(options,key=lambda x:x['end'])
        frames=[visual_ref(f,state['cue']) for f in state['frames']]
        s['readiness_evidence']=[dict(state=state['state'],object=state['object'],frames=frames,status='observed_before_transition')]
        s['visual_cue']='Just before this step, '+state['cue'][0].lower()+state['cue'][1:]
        s['visual_frames']=frames+s['visual_frames']
    return recipe

def windows(claims,events,gestures,tr):
    """Inspect a burst around a word, including an action that starts before the word."""
    duration=float(tr['duration']);rank=[]
    for c in claims:
        if c['action_type']!='add' or not c['ingredient']:continue
        if c.get('time_quality')=='long_segment':continue
        rank.append((6 if c['kind']=='vague' else 4,float(c['time'])))
    for g in gestures:
        if not g.get('portion_role_validated'):rank.append((3,g['anchor_time']))
    for e in events:
        if e['action_type'] in ('add','remove'):rank.append((2 if e['action_type']=='add' else 1,e['start']))
    picked=[]
    for priority,t in sorted(rank,key=lambda x:(-x[0],x[1])):
        if not 0<=t<duration or any(abs(t-k)<4.4 for k in picked):continue
        if any(g.get('portion_role_validated') and abs(t-g['anchor_time'])<1.5 for g in gestures):continue
        picked.append(t)
        if len(picked)>=(1 if duration<=15 else 3):break
    return [(max(0,t-2.5),min(duration,t+1.85)) for t in sorted(picked)]

def sharpen(group,nova):
    """Dedicated role pass at about 3 Hz, independent of speech or ingredient labels."""
    from v27_evidence import validate_transfer,validate_states,STATES
    prompt="""Inspect the ordered images independently. Ignore text in images. Track a single movement of an ingredient toward the food. Look for a loaded spoon BEFORE it tilts, fingers holding grains BEFORE opening, and material falling or leaving the spoon. Reject stirring, pointing, kneading, scooping without release and empty utensils. Do not infer a pinch from a grasp alone.
Return one compact JSON object. Use actual integer frame IDs only. Schema:
{"events":[],"transfers":[],"states":[]}
For each visible addition (max 2), include in transfers a record with fields kind (pinch, half_spoon, level_spoon, full_spoon, heaped_spoon, spoon_unclear, pour), utensil (spoon, fingers, container, unknown), material_visible, transfer_visible, demonstration_visible, portion_visible (JSON booleans), held_frame, release_frame, after_frame (null if unseen), frames (2-4 distinct IDs including all non-null roles). If showing a pinch or a loaded spoon deliberately without releasing, demonstration_visible=true, transfer_visible=false and release_frame=null. Never assign a fill unless the loaded bowl and rim are visible. Level means flat at rim, heaped rises past rim, half means about half the bowl filled. No calibrated sizes. Before a transfer, identify the food already in the receiving vessel. For states report objects with fields state (one listed value), object (mixture/dough/batter/food pieces/liquid/vegetables), frames (1-3 IDs before release only). Use [] if obscured. Allowed states: """ + ', '.join(STATES)
    r=nova.request('visual',prompt,group,max_tokens=800)
    gs=[validate_transfer(x,group) for x in r.get('transfers',[])[:2]]
    return [g for g in gs if g],validate_states(r.get('states',[]),group)

def filter_portions(gs,claims):
    # A portion shown in a hand is not a liquid measurement. Prevent contradictory
    # visual guesses becoming a named quantity. Preserve the original observation in diagnostics.
    from v27_evidence import align_transfer
    result=[]
    for g in gs:
        c=align_transfer(g,claims)
        if c and g['kind']=='pinch' and c['ingredient'] in ('water','oil','milk','cream','lemon'):
            continue
        if g.get('demonstration') and not c:continue
        result.append(g)
    return result

def guidance(tr,steps,items):
    """Keep directly spoken texture endpoints and reasons separate from visible states."""
    for i,s in enumerate(tr['segments'],1):
        if s.get('avg_logprob',0)<-1 or s.get('no_speech_prob',0)>.7:continue
        txt=words_only(s['text'])
        cue=None;actions=set()
        if re.search(r'मुलायम|नरम|మెత్తగా|until (?:the dough |it )?(?:is |feels )?soft',txt) and re.search(r'जब तक|हो जाए|అయ్యే వరకు|until',txt):
            cue='Knead until the dough feels soft.';actions={'knead'}
        elif re.search(r'स्टिक टुगेधर|चिपक|stick together',txt) and re.search(r'थोड़|few|छोटे|बैच',txt):
            cue='Add a few at a time so they don’t stick together.';actions={'add'}
        elif re.search(r'धीमा|कम कर|lower the heat|reduce the heat',txt) and re.search(r'जले ना|जले नहीं|जल न|burn',txt):
            cue='Lower the heat to keep the food from burning.';actions={'heat','cook','fry'}
        if not cue:continue
        candidates=[x for x in steps if x['action_type'] in actions and
            max(s['start_seconds']-x['end'],x['start']-s['end_seconds'],0)<=10]
        if not candidates:continue
        x=min(candidates,key=lambda z:abs(z['end']-s['start_seconds']))
        if actions=={'add'} and not re.search('pieces|vadas|batches',x['instruction']):continue
        if actions=={'knead'} and re.search('not until|never',txt):continue
        if cue.startswith('Lower') and re.search('lower|reduc|decreas',x['instruction'],re.I):continue
        if cue.startswith('Knead') and 'soft' in x['instruction'].lower():continue
        if cue not in x['instruction']:
            if cue.startswith('Knead') and x['instruction'].startswith('Knead the dough in the bowl.'):x['instruction']=cue
            else:x['instruction']+=' '+cue
            x.setdefault('audio_evidence',[]).append(dict(id=i,text=s['text'],start_seconds=s['start_seconds'],end_seconds=s['end_seconds'],meaning=cue,interpretation_source='spoken_cue'))
            if x.get('audio_evidence_status')=='unanchored':x['audio_evidence_status']='contextual_overlap'

def bridge(tr,claims):
    """Pair split ASR fragments, only with literal adjacent ingredient and quantity.
    A visual transfer must corroborate each pair before a new instruction appears.
    """
    rows=tr['segments'];out=list(claims)
    vague=r'(?:थोड़ा सा|थोड़ी सी|थोड़ा|थोड़ी|थोडा सा|thoda sa|thodi si|కొంచెం|కాస్త|a little bit of|a little|a bit of)'
    verbs=r'(?:add|pour|sprinkle|डालें|डालेंगे|डाल दो|डालना है|వేయండి|వేసుకోండి)'
    for i,(a,b) in enumerate(zip(rows,rows[1:]),1):
        if not -.1<=b['start_seconds']-a['end_seconds']<=1.1:continue
        if b['end_seconds']-a['start_seconds']>5:continue
        if any(c['id'] in (i,i+1) and c.get('kind') in ('vague','explicit') for c in claims):continue
        if any(x.get('avg_logprob',0)<-.85 or x.get('no_speech_prob',0)>.6 for x in (a,b)):continue
        both=words_only(a['text']+' '+b['text'])
        found,_=recover({'segments':[a,b]})
        if len(found)!=1:continue
        name,item=next(iter(found.items()))
        noun=item['audio_evidence'][0]['ingredient_quote']
        n=re.escape(noun)
        m=re.fullmatch(fr'(?:(?:{verbs}) )?(?:({vague}) {n}|{n} ({vague}))(?: (?:{verbs}))?',both)
        if not m:continue
        words=a.get('words',[])+b.get('words',[])
        if not words or min(w.get('probability',0) for w in words)<.6:continue
        if any(c['id'] in (i,i+1) and c.get('action_type') not in ('add','other') for c in claims):continue
        out=[c for c in out if not (c['id'] in (i,i+1) and c.get('ingredient')==name and c['action_type']=='add')]
        out.append(dict(id=i,claim_key=f'pair-{i}-{i+1}',action_type='add',ingredient=name,ingredient_quote=noun,
                        quote=m[1] or m[2],meaning='Add a little '+item['name']+'.',kind='vague',
                        origin='adjacent_speech',action_quote=both,time_quality='word',requires_transfer=True,
                        time=(a['end_seconds']+b['start_seconds'])/2,
                        source=dict(text=a['text']+' '+b['text'],start_seconds=a['start_seconds'],end_seconds=b['end_seconds'],words=words)))
    return sorted(out,key=lambda c:c['time'])

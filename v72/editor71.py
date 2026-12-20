"""Speech-first reconciliation, inventory and cooking decisions."""
import re,copy,json
import cook,roles,timeline,measures,integrated
from perception71 import PLAN,PRO,leak,near,v
NEG=r"\b(?:optional|if|unless|may|instead|skip|without|not|never|avoid|omit|don't|could|or)\b|अगर|बिना|मत |వద్దు"
PREP=r'\b(?:cut|chop|dice|mince|slice|chopping|cutting|dicing|slicing)\b'
CLEAN=r"^(?:fetch|retrieve|clean (?:the |your )?(?:kitchen|counter|hands|worktop)|wash (?:your |the )?hands|wipe (?:the )?counter|put .* back (?:in|into) (?:the )?(?:fridge|cabinet)|take out (?:the |a )?(?:pan|plate|spatula))\b"
def inventory(tr):
    ledger,recaps=measures.ledger(tr)
    withheld=[]
    for c in measures.literal_quantity_claims(tr):
        if any(v.claim_identity(q)==v.claim_identity(c) for q in ledger):continue
        text=tr['segments'][c['id']-1]['text'].lower()
        prefix=re.split(r"\b(?:depends? if|depending on|if you (?:want|like|prefer))\b",text)[0]
        if c['id'] in recaps:reason='recap'
        elif (prefix!=text and c['source']['text'].lower() in prefix and not c.get('requires_transfer')
              and not re.search(NEG,prefix) and not re.search(r'\d/\d|and a half|\bto (?:one|two|three)\b',text)):
            if c['ingredient']=='chili' and 'powder' in c['ingredient_quote']:c['ingredient']='chili powder'
            ledger.append(c);continue
        else:reason='conditional, incomplete or ambiguous'
        withheld.append(dict(segment=c['id'],ingredient=c['ingredient'],quote=c['quote'],reason=reason))
    ledger.sort(key=lambda c:c['time'])
    foods={}
    for x in cook.recover(tr)[0].values():
        ref=x['audio_evidence'][0]
        text=tr['segments'][ref['id']-1]['text']
        left=re.split(r"\bif you(?:'d)? like\b",text,flags=re.I)[0]
        if re.search(NEG,left,re.I) or roles.disposal(text):continue
        if left!=text and not v.contains_phrase(left,x['name']):continue
        foods[x['name']]=x
    # Cover literal named seasonings outside the legacy alias dictionary.
    for i,row in enumerate(tr['segments'],1):
        if not v.reliable(row) or re.search(NEG,row['text'],re.I):continue
        for m in re.finditer(r'\b(?:season|flavou?r|balance the flavou?r|finish|garnish) (?:it )?with ([a-z]+(?: [a-z]+){0,2}?)(?= and |[,.!?]|$)',row['text'].lower()):
            name=m[1]
            if name.split()[-1] in ('sauce','vinegar','oil','juice','herbs','seeds','powder','paste','syrup','zest') and roles.classify(name,[])=='food' and not re.search('your|this|that|some|everything|little|more|bit|just|only|pinch|handful|spoon|cup',name):
                foods.setdefault(name,dict(name=name,audio_evidence=[timeline.speechref(i,row)]))
    return ledger,recaps,foods,withheld

def compose(tr,caps,ledger,recaps,foods,runner):
    rows=[]
    for i,s in enumerate(tr['segments'],1):
        text=re.sub(r'(?<!\S)(\S+(?:\s+\S+){0,3})(?:\s+\1){4,}(?!\S)',r'\1',s['text'])
        rows.append([i,s['start_seconds'],s['end_seconds'],text[:550]])
    data=dict(speech=rows,captions=caps,recap_ids=recaps,named_foods=list(foods),
        quantities=[dict(Q=i,speech=c['id'],name=c['ingredient'],value=measures.amount(c)) for i,c in enumerate(ledger,1)])
    return runner.run([('compose',PRO,[],PLAN+'\n'+json.dumps(data,ensure_ascii=False))])[0]

def build(d,tr,frames,caps,book):
    ledger,recaps,foods,held=book
    ids={c['id'] for c in caps};audit=[]
    seg=tr['segments']
    rows=[]
    for raw in d.get('steps',[]) if isinstance(d.get('steps'),list) else []:
        if not isinstance(raw,dict):continue
        row=copy.deepcopy(raw)
        for key,allowed in [('frames',ids),('speech',range(1,len(seg)+1))]:
            vals=row.get(key,[])
            row[key]=[x for x in vals if type(x)==int and x in allowed] if isinstance(vals,list) else []
            if row[key]!=vals:audit.append(['partial citation',key])
        names=timeline.foodnames(row)
        row.update(foods=names,before=None,after=None,cue=None)
        q=row.get('measure')
        if isinstance(q,str) and re.fullmatch('Q?[0-9]{1,3}',q):q=int(q.lstrip('Q'))
        if type(q)!=int or not 1<=q<=len(ledger):q=None
        if q:
            c=ledger[q-1]
            if names and c['ingredient'] not in names:q=None
            elif c['id'] in row['speech'] or any(abs(j-c['id'])==1 for j in row['speech']):
                row.update(foods=[c['ingredient']],speech=[c['id']],action='add')
            else:q=None
        row['measure']=q
        if not row['speech']:row['foods']=[]
        if re.match(CLEAN,str(row.get('instruction','')),re.I):continue
        rows.append(row)
    data=dict(steps=rows,title=d.get('title'),questions=d.get('questions') if isinstance(d.get('questions'),list) else [])
    base,claims,dec=timeline.build(data,tr,frames,ledger,recaps)
    audit.extend(dec)
    # Leave separate additions intact until after evidence binding.
    r=roles.apply(integrated.prepare(base,tr,claims),tr)
    items={x['name']:x for x in r['ingredients']}
    source=' '.join(s['text'] for s in seg)
    for name,val in foods.items():
        if name not in items and not any(x.endswith(' '+name) or x.startswith(name+' ') or x==name+'s' for x in items):
            items[name]=dict(val,name=name,amount=None,recognition_status='spoken_mention_only')
    for name in list(items):
        if name in ('dough','batter','egg mixture','omelette','omelet','mixture','dish','vades','vadas') and not re.search(r'\b(?:ready[ -]made|store[ -]bought|prepared|leftover|frozen|premade) '+re.escape(name)+r'\b',source,re.I):
            if not items[name].get('amount') and (len(items)>1 or name in ('mixture','dish')):items.pop(name)
    one=bool(re.search(r'\b(?:an|one|1) egg\b',source,re.I) and not re.search(r'\b(?:more|another|two|three|four|\d+) eggs?\b',source,re.I))
    if one and ('egg' in items or 'eggs' in items):
        x=items.pop('eggs',None) or items.get('egg')
        items['egg']=dict(x,name='egg',amount='1',quantity_source='speech')
    r['ingredients']=list(items.values())
    checked=[]
    from wording72 import guard
    for s in r['steps']:
        t=s['instruction'];refs=s.get('audio_evidence',[])
        if re.match(CLEAN,t,re.I):continue
        if not guard(s):
            audit.append([s.get('start'),'ambiguous speech or unsupported object'])
            continue
        if one:t=re.sub(r'\beggs\b','egg',t,flags=re.I)
        if re.search(r'\bchili(?: powder)?\b',t,re.I) and 'Adjust to taste.' in t and 'spicy' in source.lower():
            t=t.replace('Adjust to taste.','Add more if you like it spicy.')
        if 'chili' in t.lower() and re.search(r'\bspicy\b',source,re.I) and re.search('if you want|to taste',source,re.I) and 'taste' not in t.lower() and 'spicy' not in t.lower():t+=' Add more if you like it spicy.'
        s['instruction']=re.sub(r'\bteaspoonful(s?)\b',r'teaspoon\1',t)
        if refs:
            # Anchor narration to a specific source, never the first frame of a broad guess.
            def rank(a):
                line=a['text'].lower()
                return (bool(a.get('claim_key')),sum(n in line for n in s.get('foods',[])),
                        bool(re.search(PREP,line)) if re.search(PREP,t,re.I) else bool(re.search(r'into|in the|pour|डाल',line)),
                        -a['start_seconds'])
            ref=max(refs,key=rank)
            if s['action_type']=='add':
                locations=[a for a in refs if re.search(r'\b(?:in|into|over) (?:the |a )?(?:pan|pot|bowl)',a['text'],re.I)]
                if locations and not ref.get('claim_key'):ref=max(locations,key=rank)
            s['speech_anchor']=ref['id']
            s.update(start=ref['start_seconds'],end=ref['end_seconds'],time_source='transcript',watch_from=max(0,ref['start_seconds']-.8))
            if len(refs)>3 and re.search(PREP,t,re.I):
                narrow=[a for a in refs if any(n in a['text'].lower() for n in s.get('foods',[])) and re.search(PREP,a['text'],re.I)]
                if narrow:
                    exact=min(narrow,key=lambda a:len(a['text']))
                    s.update(audio_evidence=[exact],start=exact['start_seconds'],end=exact['end_seconds'],speech_anchor=exact['id'],watch_from=max(0,exact['start_seconds']-.8))
        if re.search(r'\bstir\b',t,re.I) and refs:
            for a in refs:
                words=seg[a['id']-1].get('words',[])
                if not isinstance(words,list):continue
                w=next((w for w in words if re.fullmatch(r'stir[.,]?',w['word'].lower().strip())),None)
                if w:s.update(start=w['start'],watch_from=max(0,w['start']-.8))
        checked.append(s)
    # Recover simple explicit spoken operations independently of visual planning.
    for sid,s0 in enumerate(seg,1):
        line=s0['text'].strip().lower()
        if not v.reliable(s0) or re.search(NEG,line) or roles.disposal(line):continue
        for pattern,action,txt in [
            (r'^whisking (?:the |it|until|everything)', 'whisk','Whisk until evenly mixed.'),
            (r'^turning the (stove|burner) on','heat','Turn on the stove.'),
            (r'^trying to spread the oil around in the pan','spread','Tilt the pan to spread the oil over the base.')]:
            phrase=line+' '+(seg[sid]['text'].lower() if sid<len(seg) and seg[sid]['start_seconds']-s0['end_seconds']<2 else '')
            if re.match(pattern,phrase) and not any(action in z['instruction'].lower() and abs(z['start']-s0['start_seconds'])<20 for z in checked):
                checked.append(dict(action_type=action,start=s0['start_seconds'],end=s0['end_seconds'],watch_from=max(0,s0['start_seconds']-.8),
                    instruction=txt,audio_evidence=[timeline.speechref(sid,s0)],visual_frames=[],visual_cue=None,time_source='transcript',
                    audio_evidence_status='literal_direction',foods=[]))
    r['steps']=checked
    r['questions']=[q for q in r.get('questions',[]) if isinstance(q,str) and re.search(r'how (?:much|many|long|hot)|what (?:temperature|heat|ingredient|liquid|amount|spice)|which (?:ingredient|seasoning)|how .*tell|when .*ready',q,re.I) and not re.search(r'why|purpose|frame|segment',q,re.I)][:3]
    for s in checked:
        s['instruction']=re.sub('^Mix the omelette mixture[.]$', 'Mix the eggs together.',s['instruction']) if 'eggs' in items else s['instruction']
    if not checked:raise ValueError('No actionable cooking evidence')
    for item in r['ingredients']:
        if item.get('amount'):item['amount']=re.sub('teaspoonful','teaspoon',item['amount'])
    for s in r['steps']:
        s['instruction']=re.sub(r'\binto bowl\b','into the bowl',s['instruction'],flags=re.I)
        s['instruction']=re.sub(r'^Stir mixture in bowl','Stir everything together',s['instruction'],flags=re.I)
        s['instruction']=re.sub(r'^Use a meat tenderizer to whack the meat\.', 'Pound the meat with a meat tenderizer.',s['instruction'],flags=re.I)
    return r,claims,audit

def finish(r,ledger,held):
    steps=[]
    for s in sorted(r['steps'],key=lambda s:s['start']):
        a=s['instruction'].lower()
        if re.search(PREP,a) and not re.search(r'\b(?:again|another|finer|more|remaining)\b',a):
            nouns=set(s.get('foods',[]))
            prev=next((p for p in reversed(steps) if re.search(PREP,p['instruction'],re.I) and
                       ((nouns and nouns==set(p.get('foods',[]))) or (nouns and all(re.search(r'\b'+re.escape(n)+r's?\b',p['instruction'],re.I) for n in nouns))) and
                       (abs(p['start']-s['start'])<8 or {x['id'] for x in p['audio_evidence']}&{x['id'] for x in s['audio_evidence']})),None)
            if prev and not re.search(r'\b(?:slice|mince|julienne)\b',a):
                prev.setdefault('also_observed',[]).append(s);continue
        if steps and s.get('action_type')=='add' and steps[-1]['action_type']=='add' and s.get('foods') and s['foods']==steps[-1].get('foods') and all(re.match(r'Add (?:a little|the .+ a little at a time)',x['instruction'],re.I) for x in [s,steps[-1]]):
            p=steps[-1]
            p.setdefault('repeat_steps',[]).append(s)
            p['instruction']='Add the '+s['foods'][0]+' a little at a time.'
            p['audio_evidence']+=s['audio_evidence']
            p.setdefault('replay_times',[p['watch_from']]).append(s['watch_from'])
            p.setdefault('transfer_evidence',[]).extend(s.get('transfer_evidence',[]))
            p['end']=max(p['end'],s['end'])
            continue
        steps.append(s)
    r['steps']=steps
    keys={x.get('claim_key') for s in steps for x in s['audio_evidence']}
    r['unplaced_evidence']=[dict(ingredient=c['ingredient'],quote=c['quote'],segment=c['id'],reason='unplaced spoken amount') for c in ledger if v.claim_identity(c) not in keys]
    r['held_mentions']=held
    return r

def promote(s,d,g):
    cue=timeline.clean(d.get('cue'),190)
    if not cue or leak(cue) or d.get('same_food') is not True or not timeline.supported(cue,''):return False
    if re.search(r'ready|done|unchanged|consistent|remains? (?:the )?same|same|maintain|no change|as it is|seems|temperature|safe|doneness|cooked through|feel|smell|taste|slightly altered|without change',cue,re.I):return False
    if not re.search(r'becom|turn|thicken|darken|smooth|thinner|lighter|golden|less |more |from .+ to |reduc|start|begins?|no longer|evaporat|clump|soften|dissolv',cue,re.I):return False
    def pick(x):return near(x,g)
    a,b=pick(d.get('before',d.get('from'))),pick(d.get('after',d.get('to')))
    if not a or not b or b.time<=a.time:return False
    decision=timeline.clean(d.get('decision'),120)
    linked='until' in s['instruction'].lower() or bool(decision and not leak(decision) and re.search(r'\b(?:when|until|stop|before|ready|proceed|next|once)\b',decision,re.I))
    if not linked:return False
    vf=[v.visual_ref(f,cue) for f in (a,b)]
    s.update(visual_cue=cue,change_evidence=vf,readiness_evidence=[dict(status='observed_change',frames=vf,state=cue)])
    return True

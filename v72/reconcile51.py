"""Resolve contradictions in a proposed recipe before ordering detail inspections."""
import re,copy,consistency
import v2_engine as v
from measures import amount
ADD=r'^(?:add|pour|tip|sprinkle|drizzle|season|put)\b'
OPTION=r"\b(?:if you(?:'d| would)? like|optional(?:ly)?|as a substitute|alternatively|you (?:can|could) (?:also )?use|instead of)\b"
NEG=r"\b(?:never|skip|avoid|omit|without|not|don.t|unless|if|instead|optional)\b|मत |नहीं|వద్దు"
POWDER=r'\b(?:spices?|seasoning|powders?|masala)\b'
LIQUID=r'\b(?:liquid|water|stock|broth|wine|milk|juice|oil|vinegar|slurry)\b'
def norm(s):
    return v.words_only(s)
def sentence(s):
    s=s.strip()
    return s[:1].upper()+s[1:]+('' if s.endswith(('.','?','!')) else '.')
def isadd(x):
    return x.get('action_type')=='add' or bool(re.match(ADD,x['instruction'],re.I))
def signature(s):
    return re.sub(r'\b(?:more|another|some|again|the)\b *','',norm(s)).strip()
def confirmed(c,seg):
    s=seg[c['id']]
    if c.get('quantity_confidence')!='supported' or not v.reliable(s):return False
    if c.get('time_quality')!='word' or re.search(NEG,s['text'],re.I):return False
    phrase=norm(s['text'])
    prev=seg.get(c['id']-1)
    if prev and v.reliable(prev) and -.25<=s['start_seconds']-prev['end_seconds']<=1:
        left=re.split(r'[.!?।]',prev['text'])[-1]
        if re.search(NEG,left,re.I):
            # A completed optional substitution can precede a fresh declaration.
            # Never break a negation, a bare conditional, or a joined claim.
            alternative=re.search(r"\b(?:you (?:can|could) (?:also )?use|alternatively use)\s+\w+",left,re.I)
            new_clause=re.search(r"\b(?:we re|we are|i m|i am) (?:now )?going to (?:add|put|sprinkle|pour|mix in|take)\b",phrase)
            if (not alternative or not new_clause or re.search(r"\b(?:never|not|don.t|skip|omit|without|unless|avoid|instead)\b|नहीं|मत |వద్దు",left,re.I)
                or not v.contains_phrase(phrase[new_clause.end():],c['ingredient_quote'])
                or c.get('context_segment')):return False
        if (str(c.get('claim_key','')).startswith(('joined-','spoken-')) and
            re.search(r'\b(?:season(?: it| this)? with|add|sprinkle|pour|put)(?: just)?$',norm(left))
            and phrase.startswith(norm(c['action_quote']))):return True
    if str(c.get('claim_key','')).startswith('indic-') and c.get('context_segment'):
        return True
    return v.contains_phrase(phrase,c['ingredient_quote']) and bool(re.search(r'\b(?:add|adding|put|sprinkle|pour|mix in|season with|take)\b|डाल|छिड़क|వేయ|వేస',phrase))
def recover(steps,claims,used,ledger,seg,audit,blocked):
    for j,c in enumerate(ledger,1):
        if j in used or j in blocked or not confirmed(c,seg):continue
        name=c['ingredient']
        if any(isadd(s) and (name in s.get('foods',[]) or v.contains_phrase(s['instruction'],name)) and
               (any(a['id']==c['id'] for a in s['audio_evidence']) or abs(s['start']-c['time'])<3) for s in steps):continue
        start=c['source']['start_seconds']
        text='Add '+amount(c)+(' of ' if c['kind']=='explicit' else ' ')+name+'.'
        step=dict(restored_amount=True,action_type='add',instruction=text,foods=[name],start=start,end=c['source']['end_seconds'],
            watch_from=max(0,start-.8),time_source='transcript',visual_frames=[],visual_cue=None,
            audio_evidence=[v.source_ref(c)],audio_evidence_status='literal_direction')
        k=next((k for k,x in enumerate(steps) if x['start']>start),len(steps))
        steps.insert(k,step);claims.append(c);used.add(j)
        audit.append(['Q'+str(j),'recovered from speech only'])

def resolve(steps,items,questions,seg,audit,ledger,claims):
    speech=' '.join(s['text'] for s in seg.values())
    confirmed_text=' '.join(re.split(OPTION,part,flags=re.I)[0] for part in re.split(r'[.!?।]',speech))
    qs=[x for x in questions if isinstance(x,str) and not re.search(r'\b(?:frame|segment|timestamp|fps|model)\b',x,re.I)]
    qtext=' '.join(qs)
    kept=[];uncertain=set();removed=set()
    restored=[s for s in steps if s.get('restored_amount')]
    steps=[s for s in steps if not s.get('restored_amount')]
    for s in steps:
        t=s['instruction'];cue=s.get('visual_cue') or ''
        cited=' '.join(a['text'] for a in s['audio_evidence'])
        measured=any(a.get('quantity_quote') for a in s['audio_evidence'])
        names=s.get('foods',[])
        if not measured and isadd(s):
            material=re.search(LIQUID,t,re.I)
            if material and not v.contains_phrase(cited,material[0]) and (
                    re.search(r'\b(?:white|clear|pale|unknown|unidentified|cloudy) liquid\b',cue,re.I) or
                    re.search(r'\bwhat\b[^?]*\bliquid\b',qtext,re.I)):
                removed.update(x for x in names if re.search(LIQUID,x,re.I))
                names=[x for x in names if x not in removed]
                t=re.sub(LIQUID,'liquid',t,count=1,flags=re.I)
                t=re.sub(r'^(pour|add|tip) (?:the |some )?liquid\b',r'\1 the liquid',t,flags=re.I)
                uncertain.add('liquid');audit.append([s['start'],'liquid identity withheld'])
            optional=any(v.contains_phrase(speech,x) and not v.contains_phrase(confirmed_text,x) for x in names)
            if re.search(POWDER,t+' '+cue,re.I) and (optional or re.search(OPTION,cited,re.I) and not any(v.contains_phrase(confirmed_text,x) for x in names)):
                removed.update(names);names=[]
                t='Add the spice mixture.'
                # A spoken list preceding an optional alternative identifies mentions
                # only. Never assign powders by color or assume their amounts.
                uncertain.add('spices')
                audit.append([s['start'],'optional ingredient withheld'])
        # Remove ungrounded list-only ingredients such as spices inferred from color.
        s['foods']=[x for x in names if measured or v.contains_phrase(cited,x) or v.contains_phrase(t,x)]
        if s['foods']!=names:audit.append([s['start'],'unattached ingredient omitted'])
        t=re.sub(r'\binto pan\b','into the pan',t,flags=re.I)
        t=re.sub(r'^stirfry ','Stir-fry ',t,flags=re.I)
        s['instruction']=sentence(t)
        if s['instruction'] in ('Add the spice mixture.',) or 'liquid' in uncertain and 'liquid' in t.lower():
            for f in s['visual_frames']:f['observation']=s['instruction']
        if cue and not (s.get('change_evidence') or re.search(r'\b(?:thick|smooth|rough|coats?|thin|golden|dark|pale|bright|dry|clumps?|bubbl\w+|glossy|sticky|separate\w*|soft|stiff|firm|crumbly|wilt\w+|foamy|translucent)\b',cue,re.I)):
            s['visual_cue']=None;s.pop('readiness_evidence',None)
        if not measured and isadd(s) and kept and isadd(kept[-1]):
            prev=kept[-1]
            gap=s['start']-prev.get('_last',prev['end'])
            repeated=any(re.search(r'\b(?:again|another|second|remaining|more|rest of|repeat)\b|फिर|మళ్ళీ',a['text'],re.I)
                and a['id'] not in [x['id'] for x in prev['audio_evidence']] for a in s['audio_evidence'])
            if (not repeated and -1<=gap<=2.5 and signature(prev['instruction'])==signature(s['instruction'])
                and s['visual_frames'] and prev['visual_frames'] and not any(a.get('quantity_quote') for a in prev['audio_evidence'])):
                prev['_last']=s['end']
                prev.setdefault('possible_repeats',[]).append(s['start'])
                continue
        kept.append(s)
    for s in kept:
        s.pop('_last',None)
        if s.get('possible_repeats'):audit.append([s['start'],'continuous or repeated view',len(s['possible_repeats'])])
    kept=consistency.check(kept,claims,speech,audit,isadd)
    if not any(re.search(r'\bliquid\b',s['instruction'],re.I) for s in kept):
        qs=[q for q in qs if not re.search(r'\bliquids?\b',q,re.I)]
    for s in restored:
        k=next((j for j,x in enumerate(kept) if x['start']>s['start']),len(kept))
        kept.insert(k,s)
    rebuilt={}
    for s in kept:
        for name in s.get('foods',[]):
            item=rebuilt.setdefault(name,dict(name=name,amount=None,audio_evidence=[],visual_evidence=None))
            item['audio_evidence'].extend(s['audio_evidence'])
            if s['visual_frames']:item['visual_evidence']=s['visual_cue'] or s['instruction']
            for a in s['audio_evidence']:
                c=next((x for x in claims if x['ingredient']==name and x.get('claim_key') and x.get('claim_key')==a.get('claim_key')),None)
                if c:
                    item.setdefault('portions',[]).append(dict(amount=amount(c),segment=c['id'],kind=c['kind']))
                    item.update(amount=amount(c),quantity_source='speech' if c['kind']=='explicit' else 'speech_vague',quantity_confidence=c.get('quantity_confidence'))
    if 'liquid' in uncertain:
        qs=[q for q in qs if not re.search(LIQUID,q,re.I)]
        qs.insert(0,'What liquid did you pour in?')
    if 'spices' in uncertain:
        for i,row in seg.items():
            parts=re.split(OPTION,row['text'],flags=re.I)
            if len(parts)<2 or not v.reliable(row):continue
            if re.search(NEG,parts[0],re.I):continue
            for name in ('turmeric','cumin','coriander','paprika','cinnamon','ginger','cardamom','chili powder','black pepper'):
                if name not in rebuilt and v.contains_phrase(parts[0],name):
                    rebuilt[name]=dict(name=name,amount=None,recognition_status='spoken_mention_only',visual_evidence=None,
                       audio_evidence=[dict(id=i,text=row['text'],start_seconds=row['start_seconds'],end_seconds=row['end_seconds'])])
        qs=[q for q in qs if not re.search(POWDER,q,re.I)]
        if any(s['instruction']=='Add the spice mixture.' for s in kept):qs.insert(0,'Which spices were in the mixture?')
    return kept,rebuilt,list(dict.fromkeys(qs))

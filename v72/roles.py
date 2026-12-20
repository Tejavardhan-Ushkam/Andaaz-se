"""Separate food, equipment and disposal using original speech plus recipe steps."""
import re
import v2_engine as v
from timeline import speechref
TOOLS=re.compile(r'(?:(?:small|large|medium|mixing|steel|metal|glass|plastic|wooden|silicone|nonstick|non-stick|hot|gas|electric|frying|sauce|cast iron|baking|cutting|measuring) )*(?:pan|skillet|saucepan|pot|pressure cooker|wok|bowl|spatula|whisk|ladle|spoon|fork|knife|board|tray|plate|oven|stove|stovetop|burner|grater|meat tenderizer|rolling pin|mixer|blender|fridge|refrigerator|sink|counter|dustbin|trash can|garbage bin|कड़ाही|कढ़ाई|तवा|चूल्हा|कटोरी|चाकू|बर्तन|పాన్|పొయ్యి|గిన్నె|కత్తి)s?')
WASTE=re.compile(r'(?:egg ?shells?|trash|garbage|food waste|अंडे (?:के छिलके|का छिलका)|గుడ్డు పెంకు)')
DISCARD=re.compile(r'\b(?:throw(?:ing)?(?: away| out)?|discard(?:ing)?|toss(?:ing)? (?:out|away)|binning|dispose of)\b|फेंक|పారేయ|పారవే',re.I)
BIN=re.compile(r'\b(?:dustbin|garbage|bin|trash|compost|away|out)\b|कूड़|చెత్త',re.I)
SCRAP=re.compile(r'(?:.* )?(?:peels?|skins?|shells?|husks?|scraps?|pits?|stems?|seeds?|छिलके|छिलका|తొక్కలు?)')
def normalized(name):
    return re.sub(r'^(?:the|a|an) ','',name.lower().strip())
def disposal(t):
    return bool(DISCARD.search(t) and (BIN.search(t) or re.search(r'discard|dispose of|फेंक|పారేయ|పారవే',t,re.I)))
def classify(name,lines):
    n=normalized(name)
    if TOOLS.fullmatch(n):return 'equipment'
    if WASTE.fullmatch(n):return 'waste'
    if SCRAP.fullmatch(n):
        refs=[x for x in lines if v.contains_phrase(x,n)]
        if refs and any(disposal(x) for x in refs) and not any(
            re.search(r'\b(?:save|reserve|grate|add|mix|use|cook|fry|roast|keep|steep|boil)\b|डाल|వేయండి',x,re.I) for x in refs):
            return 'discarded'
    return 'food'
def note(row,i,action,text,noun):
    start=row['start_seconds']
    return dict(instruction=text,start=start,end=row['end_seconds'],watch_from=max(0,start-.8),
        time_source='transcript',action_type=action,foods=[noun],visual_cue=None,visual_frames=[],
        audio_evidence=[speechref(i,row)],audio_evidence_status='literal_direction')
VEG=r'(?:green chill?i(?:es|s)?|onions?|tomato(?:es)?|carrots?|potatoes|potato|garlic|ginger|bell peppers?|coriander|spinach|peas|mushrooms?|cabbage|cucumber|capsicum)'
def key(n):
    return re.sub(r's$','',n.replace('chilli','chili').replace('chilies','chili').replace('tomatoes','tomato').replace('potatoes','potato'))
def recover(r,tr):
    steps=r['steps']
    for i,row in enumerate(tr['segments'],1):
        if not v.reliable(row):continue
        t=row['text'].strip().lower().strip(' ,.!')
        # A needed ingredient may be spoken just before a segment boundary.
        need=re.fullmatch(r"(?:we(?:'ll)? )?need to (?:add|use|provide|put) (salt|sugar|oil|water|milk|flour|cumin|turmeric)(?: and \1)?(?: in(?:to)? the (?:pan|bowl))?",t)
        if need and not any(x['name']==need[1] for x in r['ingredients']):
            r['ingredients'].append(dict(name=need[1],amount=None,audio_evidence=[speechref(i,row)],visual_evidence=None,recognition_status='spoken_mention_only'))
        m=re.fullmatch(r"(?:i'm |i am |now )?(cutting|chopping|dicing|placing|putting|adding) (?:the )?(?:diced |chopped )?("+VEG+r")(?: (?:in|into) (?:the )?(bowl|pan|pot))?(?: now)?",t)
        if not m:continue
        verb,noun,dest=m.groups()
        add=verb in ('placing','putting','adding')
        if add!=bool(dest):continue
        name=key(noun)
        if any(s.get('action_type') in (('add','put','place','transfer','mix') if add else ('chop','cut','dice','prepare','slice')) and
               (name in key(s['instruction'].lower()) or any(key(f)==name for f in s.get('foods',[]))) and
               abs(s['start']-row['start_seconds'])<40 for s in steps):continue
        text='Add the '+noun+' to the '+dest+'.' if add else ('Dice' if verb=='dicing' else 'Chop')+' the '+noun+'.'
        s=note(row,i,'add' if add else 'cut',text,name)
        k=next((k for k,x in enumerate(steps) if x['start']>s['start']),len(steps))
        steps.insert(k,s)
        if not any(key(x['name'])==name for x in r['ingredients']):
            r['ingredients'].append(dict(name=name,amount=None,audio_evidence=s['audio_evidence'],visual_evidence=None,recognition_status='literal_direction'))
def apply(r,tr):
    rows=tr['segments']
    lines=[a['text'] for a in rows]+[s['instruction'] for s in r['steps']]
    rejected={};tools=[]
    def keep(n):
        role=classify(n,lines)
        if role=='food':return True
        rejected[n]=role
        if role=='equipment' and n not in tools:tools.append(n)
        return False
    for field in ('ingredients','spoken_mentions'):
        r[field]=[x for x in r.get(field,[]) if keep(x['name'])]
    out=[]
    for s in r['steps']:
        s['foods']=[n for n in s.get('foods',[]) if keep(n)]
        text=s['instruction']
        if disposal(text) and not re.search(r'\b(?:and|then|before|after|but|until|do not|never)\b|[,;]',text,re.I):
            r.setdefault('cleanup_notes',[]).append(s)
            continue
        out.append(s)
    r['steps']=out
    recover(r,tr)
    if not r['steps']:raise ValueError('No cooking steps after removing disposal directions')
    # A generic pairing can be guessed from a bowl. Keep unconfirmed seasoning
    # in a question when neither the source words nor a measurement identify it.
    source=' '.join(x['text'].lower() for x in rows)
    if tr.get('language')=='en' and 'pepper' not in source and 'मिर्च' not in source:
        suspect=[s for s in out if re.search(r'\bsalt and pepper\b',s['instruction'],re.I)]
        if suspect and not any(x['name']=='pepper' and x.get('amount') for x in r['ingredients']) and not any(
             'pepper' in s['instruction'].lower() for s in out if s not in suspect):
            absent={'pepper'} if v.contains_phrase(source,'salt') or any(i['name']=='salt' and i.get('amount') for i in r['ingredients']) else {'salt','pepper'}
            for s in suspect:
                s['instruction']=re.sub(r',?\s*\bsalt and pepper\b',lambda m:(' and ' if m[0].startswith(',') else ' ')+('salt' if len(absent)==1 else 'seasoning'),s['instruction'],flags=re.I).strip()
                s['foods']=[n for n in s['foods'] if n not in absent]
            r['ingredients']=[x for x in r['ingredients'] if x['name'] not in absent]
            r.setdefault('questions',[]).append('Did you use pepper as well?' if len(absent)==1 else 'Which seasonings did you use?')
    r['equipment']=tools
    r['ingredient_audit']=rejected
    r['questions']=[q for q in r.get('questions',[]) if not re.search(r'what (?:was the )?(?:object|tool|utensil).*serve',q,re.I) and not any(v.contains_phrase(q,x) for x in rejected)
        and not (re.search(r'what (?:was the )?(?:object|tool|utensil).*flip',q,re.I) and any(
            re.search(r'flip.*(?:spatula|fork|tongs)',s['instruction'],re.I) for s in out))]
    return r

def anchors(steps,tr):
    # Use the time of a matching spoken transfer, not a broad representative
    # image. A replay window is not evidence of a portion or a completed pour.
    adjusted=[]
    for s in steps:
        if not re.match(r'^(pour|drizzle|tip)\b',s['instruction'],re.I):
            adjusted.append(s);continue
        nouns=set(re.findall(r'[a-z]+',s['instruction'].lower()))-set('pour drizzle tip a an the some into in to on pan pot bowl over mixture and with of'.split())
        hits=[]
        for i,row in enumerate(tr['segments']):
            if not v.reliable(row) or abs(row['start_seconds']-s['start'])>10:continue
            t=row['text'].lower()
            if (i and v.reliable(tr['segments'][i-1]) and
                0<=row['start_seconds']-tr['segments'][i-1]['end_seconds']<=10):
                prev=tr['segments'][i-1]['text'].lower().split()
                if (prev and not re.search(r"\b(?:back|away|cabinet|fridge|later|instead|wait|heat|spread|stir|then)\b",t.split(' pan')[0])
                    and prev[-1] in ('pouring','adding','putting','drizzling','tipping')):
                    t=prev[-1]+' '+t if not re.search(r'\b(?:not|never|avoid|skip|without|if|don.t|stop)\b',' '.join(prev)) else t
            m=re.search(r'\b(?:pouring|adding|putting|drizzling|tipping)\b(.+?)\b(?:in|into|onto|over) (?:the |a )?(?:pan|bowl|pot)\b',t)
            if not m or not nouns.intersection(m[1].split()) or re.search(r'\b(?:not|never|avoid|skip|before|after|without|if)\b',t):continue
            dest=re.search(r'\b(pan|bowl|pot)\b',s['instruction'],re.I)
            if dest and not m[0].endswith(dest[1].lower()):continue
            hits.append(row['start_seconds'])
        adjusted.append(dict(s,start=hits[0]+1.7) if len(hits)==1 else s)
    return adjusted

def search_links(steps,focus,tr,claims):
    """Keep search hints separate from recipe times and quantity evidence."""
    links=[];extras=[]
    adjusted={id(s):a for s,a in zip(focus,anchors(focus,tr))}
    for i,s in enumerate(steps):
        probe=s.pop('_probe',None)
        if s['action_type']!='add':continue
        adjusted_time=adjusted.get(id(s),s)['start']
        def record(at,kind):
            if any(k!=i and x['action_type']=='add' and
                   min(s['start'],at)-2.5<=x['start']<=max(s['start'],at)+2.5
                   for k,x in enumerate(steps)):return False
            links.append(dict(index=i,time=at,source=kind))
            return True
        if adjusted_time!=s['start']:
            if record(adjusted_time,'spoken transfer') and s.get('visual_frames') and abs(adjusted_time-s['start'])>=3:
                extras.append(s['start'])
        if probe is not None and record(probe,'timeline frame'):
            extras.append(probe)
    return links,extras

def linked_step(links,steps,at,target):
    vessel={'pan':r'\b(pan|wok|skillet)\b','mixing_bowl':r'\bbowl\b'}.get(target)
    if not vessel:return None
    ids={x['index'] for x in links if abs(x['time']-at)<=2}
    if len(ids)!=1:return None
    i=ids.pop()
    if any(j!=i and s['action_type']=='add' and abs(s['start']-at)<=3 for j,s in enumerate(steps)):return None
    if re.search(vessel,steps[i]['instruction'],re.I):return i

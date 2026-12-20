"""Treat named spoken pinches separately from visual estimates."""
import re
import v2_engine as v
NAMES={'salt':'salt','pepper':'black pepper','black pepper':'black pepper','cumin':'cumin','turmeric':'turmeric','turmeric powder':'turmeric','chili powder':'chili','chilli powder':'chili','sugar':'sugar','cinnamon':'cinnamon','cardamom':'cardamom','नमक':'salt','हल्दी':'turmeric','ఉప్పు':'salt','పసుపు':'turmeric'}
rx=re.compile(r'(?<!\S)(a pinch of|one pinch of|a small pinch of|a generous pinch of|a dash of|एक चुटकी|चुटकी भर|చిటికెడు) ('+'|'.join(sorted(NAMES,key=len,reverse=True))+r')(?!\S)')
def recover(tr,claims):
    out=list(claims)
    for i,s in enumerate(tr['segments'],1):
        if s.get('avg_logprob',0)<-1 or s.get('no_speech_prob',0)>.7:continue
        text=v.words_only(s['text'])
        prev=tr['segments'][i-2] if i>1 else None
        prefix=''
        if prev and -.3<=s['start_seconds']-prev['end_seconds']<1:
            prefix=v.words_only(re.split(r'[.!?।]',prev['text'])[-1])[-60:]
        for m in rx.finditer(text):
            amount,noun=m.groups();name=NAMES[noun]
            left=(prefix+' '+text[:m.start()])[-85:]
            if re.search(r"\b(?:not|never|no|don t|without|skip|omit|optional|instead|avoid|if|less than|half|quarter|only need)\b|नहीं|मत |వద్దు",left+' '+text[m.end():m.end()+20]):continue
            if re.search(r'(?:add|season|sprinkle|put|mix|take|use|with|just|salt|then|and)\s*$',left) is None and text[:m.start()].strip() and amount.isascii():continue
            if any(c.get('id')==i and c.get('ingredient')==name and c.get('kind')=='explicit' for c in out):continue
            out=[c for c in out if not(c['id']==i and c.get('ingredient')==name and c.get('action_type')=='add')]
            words=[(w,z) for w in s.get('words',[]) for z in v.words_only(w['word']).split()]
            j=len(text[:m.start()].split());sub=words[j:j+len(m[0].split())]
            exact=' '.join(z for w,z in sub)==m[0]
            a,b=s['start_seconds'],s['end_seconds']
            if exact:
                a,b=sub[0][0]['start'],sub[-1][0]['end']
                if min(w.get('probability',1) for w,z in sub)<.35:continue
            q=amount.removesuffix(' of') if amount.isascii() else 'a pinch'
            out.append(dict(id=i,claim_key=f'spoken-{i}-{j}',ingredient=name,ingredient_quote=noun,
                meaning=f'Add {q} of {name}.',quote=q,kind='explicit',origin='literal_quantity_phrase',
                source=dict(text=m[0],start_seconds=a,end_seconds=b),action_type='add',action_quote=m[0],
                time=(a+b)/2 if exact else a,time_quality='word' if exact else 'long_segment',
                quantity_confidence='supported' if exact else 'confirm',mentioned_ingredients=[]))
    return sorted(out,key=lambda c:c['time'])
def finish(r,tr,claims):
    txt=' '.join(s['text'].lower() for s in tr['segments'])
    if re.search(r'\bolive oil\b',txt) and not re.search(r'\boil\b',txt.replace('olive oil','')):
        for item in r['ingredients']:
            if item['name']=='oil':item['name']='olive oil'
    for c in claims:
        if not str(c.get('claim_key','')).startswith('spoken-'):continue
        matches=[s for s in r['steps'] if any(a.get('claim_key')==c['claim_key'] for a in s.get('audio_evidence',[]))]
        if not matches:continue
        step=matches[0]
        if step.get('action_type')=='add' and step['instruction'].lower() in ('add '+c['ingredient']+'.','add a little '+c['ingredient']+'.'):
            step['instruction']=c['meaning']
        # Narration can lag the action; keep the directly narrated order for a quick stir.
        tail=txt.split(c['action_quote'],1)[-1] if c['action_quote'] in txt else ''
        if not re.match(r'^[.,! ]*(?:i.m going to |now |then )?(?:give (?:it|this) a quick stir|stir)',tail):continue
        mix=next((s for s in r['steps'] if s.get('action_type')=='mix' and abs(s['start']-c['time'])<=2 and not s.get('audio_evidence')),None)
        if mix and r['steps'].index(mix)+1==r['steps'].index(step):
            r['steps'].remove(mix);r['steps'].insert(r['steps'].index(step)+1,mix)
    # Keep an explicit final direction next to the stir, with a speech citation.
    if r['steps'] and r['steps'][-1].get('action_type')=='mix' and not any('set it aside' in x['instruction'].lower() for x in r['steps']):
        for i,s in reversed(list(enumerate(tr['segments'],1))):
            if not v.reliable(s):continue
            if re.search(r"\bstir[.! ,]+(?:i.m going to |then |and )?set it aside[.! ,]*(?:and next[, ]*)?$",s['text'],re.I) and abs(r['steps'][-1]['start']-s['start_seconds'])<=4:
                step=r['steps'][-1]
                step['instruction']=step['instruction'].rstrip()+' Set it aside.'
                step.setdefault('audio_evidence',[]).append(dict(id=i,text=s['text'],start_seconds=s['start_seconds'],end_seconds=s['end_seconds'],action_quote='set it aside',interpretation_source='literal_direction'))
                break
    return r

"""Recover an addition spanning adjacent ASR segments without moving its word anchor."""
import re
import v2_engine as v

verb = re.compile(r'(?:^| )(?:season(?: it| this| the mixture)? with|add|sprinkle|pour|put)(?: just)?$')
block = re.compile(r'\b(?:not|never|no|don t|dont|without|skip|omit|optional|instead|avoid|if|unless|rather|except|stop|wait|shouldn t|can t|won t)\b|नहीं|मत |వద్దు')
def recover(tr, claims):
    out=list(claims)
    rows=tr['segments']
    for i,(a,b) in enumerate(zip(rows,rows[1:]),2):
        if not (v.reliable(a) and v.reliable(b)): continue
        if not -.25 <= b['start_seconds']-a['end_seconds'] <= 1: continue
        left=v.words_only(re.split(r'[.!?।]',a['text'])[-1])
        right=v.words_only(re.split(r'[.!?।]',b['text'])[0])
        m=verb.search(left)
        if not m or not right or block.search(left+' '+right): continue
        # The original words carry the timestamps. Only take the leading amount and noun.
        words=b.get('words') or []
        if not words or not a.get('words'): continue
        prev=a['words'][-len(m[0].split()):]
        if v.words_only(' '.join(w['word'] for w in prev))!=m[0].strip(): continue
        if any(not .6<=w.get('probability',0)<=1 for w in prev): continue
        if not -.25<=words[0]['start']-prev[-1]['end']<=1: continue
        for n in range(min(7,len(words)),1,-1):
            part=words[:n]
            phrase=v.words_only(' '.join(w['word'] for w in part))
            if not (right+' ').startswith(phrase+' '): continue
            if not re.match(r'^(?:a little|a bit of|some|thoda sa|thodi si) ',phrase): continue
            if right[len(phrase):].strip().split(' ')[0] not in ('','and','then','to','into','in','on','over','for','now','with'): continue
            hits=v.literal_quantity_claims(dict(segments=[dict(b,text=phrase,words=part)]))
            hit=next((c for c in hits if c['kind']=='vague' and c['action_quote']==phrase and c['time_quality']=='word'),None)
            if not hit: continue
            name=hit['ingredient']
            def same(c):
                return c.get('id')==i and c.get('ingredient')==name and c.get('action_type')=='add'
            if any(same(c) and (c.get('kind')=='explicit' or (c.get('kind')=='vague' and not c.get('requires_transfer'))) for c in out): break
            hit.update(id=i,claim_key=f'joined-{i}-0',requires_transfer=False,
                       context_segment=i-1,context_quote=m[0].strip())
            out=[c for c in out if not (same(c) and (c.get('requires_transfer') or abs(c['time']-hit['time'])<1.5))]
            out.append(hit)
            break
    return sorted(out,key=lambda c:c['time'])

# Hindi and Telugu frequently place the addition verb after the ingredient.
def indic(tr,claims):
    rows=tr['segments']
    out=list(claims)
    for i,(a,b) in enumerate(zip(rows,rows[1:]),2):
        if not -.15<=b['start_seconds']-a['end_seconds']<=1:continue
        left=v.words_only(re.split(r'[.!?।]',a['text'])[-1])
        right=v.words_only(re.split(r'[.!?।]',b['text'])[0])
        if block.search(left+' '+right) or re.search('नही|बिना|अगर|बजाय|కాదు|వేయకు|లేకుండా',left+' '+right):continue
        q=re.search(r'(?:^| )(थोड़ा सा|थोड़ी सी|थोड़ा|थोड़ी|కొంచెం|కాస్త)$',left)
        m=re.match(r'^(\S+) (डालें|डालेंगे|डाल दो|डालना है|डालिए|छिड़कें|వేయండి|వేసుకోండి|వేద్దాం|కలపండి)(?: |$)',right)
        if not q or not m:continue
        if any(x.get('avg_logprob',0)<-1 or x.get('no_speech_prob',0)>.6 for x in (a,b)):continue
        before=(a.get('words') or [])[-len(q[1].split()):]
        after=(b.get('words') or [])[:1+len(m[2].split())]
        words=before+after
        phrase=q[1]+' '+m[1]+' '+m[2]
        if not before or not after or v.words_only(' '.join(w['word'] for w in words))!=phrase:continue
        if any(not isinstance(w.get('probability'),(int,float)) or not .6<=w['probability']<=1 for w in words):continue
        if any(not -.15<=y['start']-x['end']<=1 for x,y in zip(words,words[1:])):continue
        seg=dict(text=phrase,words=words,start_seconds=words[0]['start'],end_seconds=words[-1]['end'])
        hits=v.literal_quantity_claims({'segments':[seg]})
        if len(hits)!=1 or hits[0]['time_quality']!='word' or hits[0]['kind']!='vague':continue
        h=hits[0]
        same=[c for c in out if c.get('id') in (i-1,i) and c.get('ingredient')==h['ingredient'] and c.get('action_type')=='add']
        if any(c.get('kind')=='explicit' or (c.get('kind')=='vague' and not c.get('requires_transfer')) or abs(c['time']-h['time'])>1.5 for c in same):continue
        h.update(id=i,claim_key=f'indic-{i}-0',context_segment=i-1,context_quote=q[1],requires_transfer=False)
        out=[c for c in out if c not in same]+[h]
    return sorted(out,key=lambda x:x['time'])

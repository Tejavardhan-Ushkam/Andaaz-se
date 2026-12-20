"""Bind directly spoken amounts before interpreting free-form visual actions."""
import re, math
from v2_engine import (INGREDIENT_ALIASES,words_only,_EXPLICIT_AMOUNT,_VAGUE_AMOUNT,
    _NEGATIVE,_ADD_VERB,reliable,contains_phrase)
import cook, spoken37, split41
from v2_engine import display_quantity
def literal_quantity_claims(transcript):
    aliases={}
    for name,names in INGREDIENT_ALIASES.items():
        if name in {"vadas","batter"}: continue
        for alias in names:
            alias=words_only(alias)
            if alias: aliases.setdefault(alias,name)
    # Ambiguous aliases are not used for quantity binding.
    ambiguous={words_only(a) for a in INGREDIENT_ALIASES.get("batter",())}
    aliases={a:n for a,n in aliases.items() if a not in ambiguous}
    noun="(?:"+"|".join(re.escape(x) for x in sorted(aliases,key=len,reverse=True))+")"
    patterns=[
        ("explicit", re.compile(r"(?<!\S)(?P<amount>"+_EXPLICIT_AMOUNT+r")(?: of)? (?P<noun>"+noun+r")(?!\S)",re.I)),
        ("explicit", re.compile(r"(?<!\S)(?P<noun>"+noun+r") (?P<amount>"+_EXPLICIT_AMOUNT+r")(?!\S)",re.I)),
        ("vague", re.compile(r"(?<!\S)(?P<amount>"+_VAGUE_AMOUNT+r") (?P<noun>"+noun+r")(?!\S)",re.I)),
        ("vague", re.compile(r"(?<!\S)(?P<noun>"+noun+r") (?P<amount>"+_VAGUE_AMOUNT+r")(?!\S)",re.I))
    ]
    claims=[]
    for i,seg in enumerate(transcript["segments"],1):
        if not reliable(seg): continue
        words=seg.get("words",[])
        if not words: continue
        tokens=[]; starts=[]; owners=[]; pos=0
        for w in words:
            for token in words_only(w.get("word")).split():
                starts.append(pos); tokens.append(token); owners.append(w)
                pos+=len(token)+1
        text=" ".join(tokens)
        if not tokens: continue
        # Every regex hit must coincide with word boundaries in the actual ASR.
        occupied=[]
        for kind,pat in patterns:
            for m in pat.finditer(text):
                a,b=m.span()
                idx=[j for j,x in enumerate(starts) if a<=x<b]
                if not idx or any(a<y and b>x for x,y in occupied): continue
                lo,hi=idx[0],idx[-1]
                near=" ".join(tokens[max(0,lo-4):min(len(tokens),hi+7)])
                if _NEGATIVE.search(near): continue
                # Vague amounts require a nearby positive addition verb, not
                # merely an ingredient mentioned during unrelated commentary.
                requires_transfer=kind=="vague" and not _ADD_VERB.search(near)
                if requires_transfer and (lo!=0 or hi!=len(tokens)-1 or len(tokens)>6): continue
                probs=[owners[j].get("probability") for j in idx]
                valid_probs=all(isinstance(p,(int,float)) and math.isfinite(p) and 0<=p<=1 for p in probs)
                strong=valid_probs and min(probs)>=.60 and sum(probs)/len(probs)>=.80
                # Reliable transcript plus exact contiguous phrase is still useful as
                # a spoken, confirmation-needed amount when one word is uncertain.
                # Only strong phrases are eligible for tight speech-video alignment.
                if not strong and (kind!="explicit" or not contains_phrase(seg["text"],m.group(0))):
                    continue
                if lo and tokens[lo-1].isdigit(): continue
                if kind=="explicit" and re.search(r"\d[./]\d",seg["text"]):
                    # Do not recover misleading integer fragments from decimals/fractions.
                    continue
                ni=[j for j,x in enumerate(starts) if m.start("noun")<=x<m.end("noun")]
                if not ni: continue
                ingredient=aliases[m.group("noun").casefold()]
                phrase_start=float(owners[lo]["start"]); phrase_end=float(owners[hi]["end"])
                if not 0<=phrase_start<phrase_end or phrase_end-phrase_start>8: continue
                moment=(float(owners[ni[0]]["start"])+float(owners[ni[-1]]["end"]))/2
                phrase=m.group(0); amount=m.group("amount"); iq=m.group("noun")
                source={**seg,"text":phrase,"start_seconds":phrase_start,"end_seconds":phrase_end}
                claims.append({"id":i,"claim_key":f"{i}:{lo}:{hi}","meaning":("Use "+amount+" of "+ingredient+"." if kind=="explicit" else "Add a little "+ingredient+"."),
                    "ingredient":ingredient,"ingredient_quote":iq,"action_type":"add",
                    "action_quote":phrase,"kind":kind,"quote":amount,"time":moment, "time_quality":"word" if strong else "long_segment",
                    "quantity_confidence":"supported" if strong else "confirm",
                    "requires_transfer":requires_transfer,
                    "source":source,"origin":"literal_quantity_phrase","mentioned_ingredients":[]})
                occupied.append((a,b))
    # Some ASR word lists omit or split the ingredient/unit even though the
    # segment contains the exact phrase. Recover it as heard, without word-level
    # timing or a visually matched quantity. Distinct repeated mentions are not
    # collapsed into a reliable total.
    for i,seg in enumerate(transcript["segments"],1):
        if not reliable(seg): continue
        text=words_only(seg["text"])
        if re.search(r"\d[./]\d",seg["text"]): continue
        for kind,pattern in patterns[:2]:
            for m in pattern.finditer(text):
                name=aliases[m.group("noun").casefold()]
                if any(c["id"]==i and c["ingredient"]==name and c["kind"]=="explicit" for c in claims): continue
                vicinity=text[max(0,m.start()-34):min(len(text),m.end()+40)]
                if _NEGATIVE.search(vicinity): continue
                if m.start() and text[:m.start()].split()[-1].isdigit(): continue
                start,end=seg["start_seconds"],seg["end_seconds"]
                if not 0<=start<end or end-start>45: continue
                amount=m.group("amount")
                claims.append({"id":i,"claim_key":f"{i}:segment:{m.start()}",
                     "meaning":"Use "+amount+" of "+name+".","ingredient":name,
                     "ingredient_quote":m.group("noun"),"action_type":"add","action_quote":m.group(0),
                     "kind":"explicit","quote":amount,"time":(start+end)/2,"time_quality":"long_segment",
                     "quantity_confidence":"confirm","source":{**seg,"text":m.group(0)},
                     "origin":"literal_quantity_phrase","mentioned_ingredients":[]})
    for r in claims:
        original=transcript["segments"][r["id"]-1]["text"]
        if r["ingredient"]=="chili" and re.search(r"\b(?:spicy|spiciness)\b",original,re.I) and re.search(r"\b(?:depends?|depending|to taste|if)\b",original,re.I):
            r["meaning"]+=" Adjust the chili to your preferred spiciness."
    return sorted(claims,key=lambda c:c["time"])

def ledger(tr):
    claims=literal_quantity_claims(tr)
    claims=spoken37.recover(tr,claims)
    claims=split41.indic(tr,split41.recover(tr,claims))
    for c in claims:
        if c['ingredient']=='chili' and 'powder' in (c.get('ingredient_quote') or ''):c['ingredient']='chili powder'
    kept=[]; recaps=[];rows=tr['segments']
    for i,s in enumerate(rows,1):
        group=[c for c in claims if c['id']==i and not c.get('requires_transfer')]
        if not group:continue
        previous=rows[i-2]['text'] if i>1 else ''
        text=s['text']
        summary=re.search(r"(?:that['’]s|that is|to recap|so that was|in total|to repeat)\s*[,.:]?\s*$",previous,re.I) or re.match(r"\s*(?:that['’]s|that is|to recap|in total|यानी|मतलब|అంటే)\b",text,re.I)
        repeat=re.search(r'\b(more|again|another|extra|additional|second|repeat the|remaining|rest of|twice)\b|फिर|दोबारा|మళ్ళీ',text,re.I)
        recent={(c['ingredient'],c['quote']) for c in kept if 0<=s['start_seconds']-c['source']['end_seconds']<=25}
        keys={(c['ingredient'],c['quote']) for c in group if c['kind']=='explicit'}
        if summary and not repeat and len(keys)>=2 and len(keys)==len(group) and keys<=recent:
            recaps.append(i);continue
        for c in group:
            if re.search(r"\b(omit|skip|avoid|without|instead of|optional|if|unless|do not|never|not|don.t)\b|नहीं|मत |వద్దు",text,re.I):continue
            if c['ingredient']=='chili' and 'powder' in c.get('ingredient_quote',''):c['ingredient']='chili powder'
            if c['kind']=='explicit' and re.search(r'\d[./]\d|[½¼¾⅓⅔]|\b(?:and a half|to (?:one|two|three|four|five))\b',text,re.I):continue
            kept.append(c)
    return kept,recaps

def amount(c):
    if c['kind']=='vague':return 'a little'
    q=display_quantity(c)
    for n,w in enumerate(('one','two','three','four','five'),1):
        q=re.sub(r'\b'+w+r'\b',str(n),q)
    return q

# Extend the vocabulary with literal English names returned by the timeline.
# A word-for-word source match is required. Never derive a unit from visual scale.
def new_name(name,s,i):
    if not re.fullmatch(r"[a-z][a-z -]{0,42}",name) or not reliable(s):return None
    text=s['text'].lower()
    if re.search(r"\b(?:skip|not|never|avoid|without|instead|optional|if|or|don't|less than|more than|between)\b",text):return None
    units=r"(?:cups?|tablespoons?|teaspoons?|tsp|tbsp|grams?|milliliters?|litres?|ml|kg|ounces?|pinch(?:es)?|spoonfuls?)"
    num=r"(?:\d+ \d+/\d+|\d+[./]\d+|[¼½¾⅓⅔]|\d+|one and a half|one|two|three|four|five|six|seven|eight|nine|ten|half a|a quarter of a|a)"
    pat=r"(?<![\w./-])(?P<q>(?:about |approximately )?(?:"+num+" "+units+r"|a little bit of|a little|some)) (?:of )?"+re.escape(name)+r"(?![\w-])"
    hits=list(re.finditer(pat,text))
    if len(hits)!=1:return None
    h=hits[0]
    if re.search(r"(?:\d| to|half|quarter| and a|about|approximately) $",text[:h.start()]):return None
    q=h['q'];vague=q in ('some','a little','a little bit of')
    if vague and not re.search(r'\b(?:add|put|sprinkle|pour|season|stir|mix)\b',text):return None
    words=s.get('words') or []
    pos=len(text[:h.start()].split())
    seq=words[pos:pos+len(h[0].split())]
    exact=bool(seq) and words_only(' '.join(w['word'] for w in seq))==words_only(h[0]) and all(isinstance(w.get('probability'),(int,float)) and w['probability']>=.7 for w in seq)
    a,b=(seq[0]['start'],seq[-1]['end']) if exact else (s['start_seconds'],s['end_seconds'])
    if not 0<=a<b:return None
    return dict(id=i,claim_key=f'exact-{i}-{pos}',ingredient=name,ingredient_quote=name,quote=q,
        source=dict(start_seconds=a,end_seconds=b,text=h[0]),action_type='add',action_quote=h[0],meaning='Add '+h[0]+'.',
        time=(seq[-1]['start']+b)/2 if exact else (a+b)/2,time_quality='word' if exact else 'long_segment',
        kind='vague' if vague else 'explicit',origin='literal_quantity_phrase',quantity_confidence='supported' if exact else 'confirm')

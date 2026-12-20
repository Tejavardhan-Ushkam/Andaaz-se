"""Check competing descriptions of one addition against independent speech."""
import re
import v2_engine as v

def quoted(s):
    return any(a.get('quantity_quote') for a in s['audio_evidence'])

def distinct(s):
    return any(re.search(r'\b(again|another|second|remaining|rest of|repeat|separately)\b|फिर से|మళ్ళీ',a['text'],re.I) for a in s['audio_evidence'])

def collapse(rows,speech,audit):
    # A generic description can flank a named view of the same pour.
    result=[]
    for row in rows:
        generic=row.get('_generic',False)
        named=row.get('_named',False)
        if result and (generic or named):
            prev=result[-1]
            other=prev if generic else row
            if (other.get('_named') and (prev.get('_generic') or generic)
                and not distinct(row) and not distinct(prev)
                and -1.5<=row['start']-prev['end']<=2.5
                and row['visual_frames'] and prev['visual_frames']):
                audit.append([row['start'],'generic view overlaps named addition'])
                result[-1]=other
                continue
        result.append(row)
    for s in result:
        s.pop('_generic',None);s.pop('_named',None)
    return result

def check(rows,claims,speech,audit,add):
    out=[]
    for i,s in enumerate(rows):
        if not add(s) or quoted(s) or not s['visual_frames'] or distinct(s):
            out.append(s);continue
        # Compare the direct object, excluding the food already in the pan.
        obj=re.split(r'\b(?:into|to|onto|over|in the|on the|with)\b',s['instruction'],flags=re.I)[0]
        words=re.sub(r'^(?:add|pour|tip|sprinkle|drizzle|put|mix in)\s+(?:(?:the|some|more|a|an)\s+)*','',obj.strip(' .'),flags=re.I)
        subjects=[x for x in s['foods'] if v.contains_phrase(obj,x)] or [words]
        supported=any(x and v.contains_phrase(speech,x) for x in subjects)
        generic=s['instruction']=='Add the spice mixture.'
        if generic:s['_generic']=True
        if supported and not generic and re.search(r'\b(?:turmeric|cumin|paprika|masala|spices?|seasoning|pepper|powder|coriander|cardamom|cinnamon|cloves?)\b',obj,re.I):
            s['_named']=True
        near=[c for c in claims if c.get('kind')=='explicit' and c.get('quantity_confidence')=='supported'
              and s['start']-3<=c['time']<=s['end']+1]
        if near and not re.search(r"[ऀ-ॿఀ-౿]",speech) and not supported and not generic and re.match(r'^(?:add|pour|tip|sprinkle|drizzle|put)\b',obj,re.I):
            audit.append([s['start'],'unconfirmed competing addition held for review',s['instruction']])
            continue
        out.append(s)
    return collapse(out,speech,audit)

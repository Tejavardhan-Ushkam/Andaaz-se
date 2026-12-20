"""Evidence-first wording and optional replay descriptions."""
import re
def guard(s):
    t=s['instruction'].lower().strip()
    line=' '.join(a.get('text','') for a in s.get('audio_evidence',[])).lower()
    if re.match(r'(?:clean|wash|wipe|rinse) (?:our |your |the |my )?(?:hands?|counter|worktop|it up)\b',t):return False
    if re.search(r'\b(?:chop|cut|slice|dice|mince)\b',t):
        if re.search(r'cut(?:ting)? (?:them|it) out|निकाल|తీసి|తీయ',line) and not re.search(r'\b(?:chop|slice|dice|mince)|काट|तराश|తరగ',line):return False
        if 'vegetable' in t and line and not re.search(r'vegetable|vegg|सब्ज|కూరగాయ',line):return False
    if re.search(r'\b(?:flame|heat)\b',t) and re.fullmatch(r'(?:we will )?keep it slightly[. ]*',line):return False
    return True

def annotate(r):
    for s in r.get('steps',[]):
        if s.get('visual_cue'):continue
        for link in s.get('transfer_evidence',[]):
            e=link.get('event') or {}
            if link.get('status') not in ('supported','probable') or e.get('conflict') or not e.get('valid'):continue
            if link.get('margin',0)<=.08 or abs(link.get('lag',100))>12:continue
            if link.get('direction')!=e.get('direction'):continue
            target=e.get('target')
            obs=str(e.get('observation','')).lower()
            if re.search(r'no (?:visible |clear )?|uncertain|unclear|not visible|could be|appears to be',obs):continue
            if e['direction']=='out_of':text='The cook lifts the food out of the pan.' if 'from the pan' in obs else 'Watch how the cook lifts the food out.'
            elif e.get('kind')=='pinch' and e.get('signal') in ('particles','fingers_open'):text='The fingertips open to release the pinch.'
            elif e.get('kind')=='pour' and target in ('pan','pot','bowl'):
                carrier=re.search(r'(?:from |contents of )(?:the |a )?(bowl|bottle|cup|jug|spoon)\b',obs)
                if carrier:
                    text='The cook pours from the '+carrier[1]+' into '+('another ' if carrier[1]==target else 'the ')+target+'.'
                elif e.get('signal')=='stream':
                    color=re.search(r'\b(red|yellow|white|brown|orange|green) (?:powder|stream|substance|liquid)',obs)
                    if color:text='Look for the '+color[1]+' streak as it falls into the '+target+'.'
                    else:text='Watch the stream as it flows into the '+target+'.'
                elif e.get('signal')=='particles':text='Watch how the cook sprinkles it in.'
                else:continue
            elif e.get('signal')=='particles':text='Watch how the cook sprinkles it in.'
            elif e.get('signal')=='emptied':text='Watch the container empty as the cook tips it.'
            else:continue
            s.update(visual_cue=text,cue_kind='replay_guide',cue_confidence=link['status'],cue_interval=e['interval'])
            break

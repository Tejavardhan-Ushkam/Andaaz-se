"""Replay real V7.0 proposals and actual saved frame times. Does not run live inference."""
import sys,json,zipfile,re
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
from engine71 import *
def replay(z,k,verbose=True):
    read=lambda n:json.loads(z.read(k+'/'+n+'.json'))
    tr=read('transcript');b=read('fusion_raw')
    book=editor.inventory(tr)
    fs={};events=[];captions=[];bad=0;controls=[];states=[]
    for call in b['calls']:
        g=[v.Frame(x['id'],x['time'],None) for x in call['frames']]
        if call['stage']=='compose':
            d=normalize(call['text'],'compose');continue
        try:data=normalize(call['text'],'verify')
        except ValueError:continue
        if 'frames' in data or any('caption' in str(x) for x in data.get('alternatives',[])):
            fs.update({f.id:f for f in g})
            rows,m=batch_caps(normalize(call['text'],'caption'),g)
            bad+=m['placeholders'];captions+=rows
        if 'answer' in data:
            # Only replay original real windows, not V7.0 control observations.
            if any(abs(x['start']-g[0].time)<.08 for x in b['transfer_candidates']):
                events.append(verdict(data,g))
        if 'same_food' in data:states.append((data,g))
    r,claims,audit=editor.build(d,tr,list(fs.values()),captions,book)
    pairs=process(r,tr,d,list(fs.values()),captions,book,events,claims)
    for s in r['steps']:
        if 'until' in s['instruction'].lower():
            for row,g in states:
                if s['start']-60<=g[-1].time<=s['end']+15 and editor.promote(s,row,g):break
    from wording72 import annotate
    annotate(r)
    if verbose:
        print(k,'raw placeholder rows including retries',bad,'retained',sum(leak(c['caption']) for c in captions))
        print('TOP 20',Counter(x.get('caption') for x in b['captions']).most_common(20))
        print('INGREDIENTS',[(x['name'],x.get('amount')) for x in r['ingredients']])
        for s in r['steps']:print(round(s['start'],2),s['instruction'],s.get('visual_cue') or '')
        print('LINKS',[(x['t'],x['status'],x.get('event',{}).get('interval')) for x in pairs])
    return r,pairs
if __name__=='__main__':
    with zipfile.ZipFile(sys.argv[1]) as z:
        for a in json.loads(z.read('report.json')):replay(z,a['case'])

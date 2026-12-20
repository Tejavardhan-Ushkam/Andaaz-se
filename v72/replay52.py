"""Offline. Replay only identical V5.1 model inputs. No AWS client."""
import sys,json,uuid,hashlib
from pathlib import Path
HERE=Path(__file__).resolve().parent
ROOT=HERE.parent
sys.path[:0]=[str(HERE),str(ROOT)]
import engine53
class Offline:
    def converse(self,**kw):
        raise RuntimeError("No matching response")
def read(path):
    return json.loads(path.read_text())
def run(paid=False):
    folder=ROOT/'eval42-panel1'
    panel,report=read(folder/'panel.json'),read(folder/'report.json')
    for case in 'ABCD':
        job=str(uuid.UUID(report[case]['job']))
        old=ROOT/'eval51-panel1'/job
        video=Path(panel[case]['file'])
        if hashlib.sha256(video.read_bytes()).hexdigest()!=panel[case]['sha256']:
            raise ValueError('Clip changed')
        tr=read(ROOT/'studio/artifacts/jobs'/job/'transcript.json')
        cache=read(old/'cache.json')
        if not any(c.get("stage")=="timeline" for c in cache.values()):raise ValueError("Missing V5.1 timeline")
        raw=[]
        print('\nCASE',case)
        recipe=engine53.generate_recipe(tr,video,raw.append,client=Offline(),cache=cache)
        diag=raw[-1]
        if not diag["calls"][0].get("reused"): raise RuntimeError("Timeline inputs changed. Check original files.")
        print('INGREDIENTS',[(x['name'],x.get('amount')) for x in recipe['ingredients']])
        for x in recipe['steps']:print(round(x['start'],2),x['instruction'],x.get('visual_cue') or '')
        print('QUESTIONS',recipe['questions'])
        print('DECISIONS',[x for x in diag['plan_audit'] if 'optional ingredient' not in str(x)])
        print('GESTURES',diag['pair_audit'])
        print('STATE REVIEW',diag.get('state_review'))
        print('REUSED',sum(bool(c.get('reused')) for c in diag['calls']),'NEW OR MISSING' if paid else 'UNAVAILABLE',[c['stage'] for c in diag['calls'] if not c.get('reused')])
    if paid:print('DETAIL PASS COMPLETE');return
    print('OFFLINE COMPLETE - no AWS requests, no saved recipes changed')
if __name__=='__main__':run()

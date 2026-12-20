"""Before switching, check the deployed Bedrock interface on real images."""
import sys,os,json,hashlib,zipfile,re,tempfile
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
from PIL import Image
from perception71 import *
import engine70 as old
from replay71 import replay
from editor71 import inventory
def validate(z):
    assert z.testzip() is None
    keys=[x['case'] for x in json.loads(z.read('report.json'))]
    results={}
    for k in keys:
        r,p=replay(z,k)
        steps=r['steps']
        assert [x['start'] for x in steps]==sorted(x['start'] for x in steps)
        assert len(r['questions'])<=3
        results[k]=({x['name']:x.get('amount') for x in r['ingredients']},' '.join(x['instruction'].lower() for x in steps),p,r)
    for k,t,a,b in [('B',3.77,2.7,5.3),('dough',62.433,62.663,63.964),('P2',112.64,114.3,114.3)]:
        hits=[q['event']['interval'] for q in results[k][2] if abs(q['t']-t)<.05 and q.get('event') and q['step'] is not None]
        assert any(x['start']==a and x['end']==b for x in hits),k
    i,s,_,_=results['B']
    assert i['cumin']=='1 tablespoon' and i['chili powder']=='2 tablespoons' and 'three minutes' in s
    i,s,_,r=results['dough']
    assert 'flour' in i and 'dough' not in i and 'until' in s and 'soft' in s
    assert any(x.get('change_evidence') for x in r['steps'])
    assert len({x['claim_key'] for q in r['steps'] for x in q['audio_evidence'] if x.get('claim_key')})+len(r['unplaced_evidence'])==4
    assert all(abs(x['start']-96.8)>.1 for x in results['P2'][3]['steps'])
    i,s,_,_=results['seasoning']
    assert '1 teaspoon' in i['salt'] and i['chili powder']=='a little' and 'spicy' in s
    assert {'cumin','turmeric'}<=set(results['A'][0])
    i,s,_,_=results['P1']
    assert i['egg']=='1' and 'clean' not in s and 'eggs' not in s and s.count('tomato')==1
    _,s,p,_=results['avocado']
    assert s.index('oil')<s.index('salt')<s.index('stir')
    assert any(q['kind']=='pinch' and q['status']=='speech_only' for q in p)
    assert all(not (x.get('event',{}).get('direction')=='out_of' and x['direction']=='into') for _,_,p,_ in results.values() for x in p)
    print('SAVED REPLAY PASSED. AVOCADO MOTION STILL UNVERIFIED.')
def panel(media,tmp):
    fs=[]
    for k,item in media.items():
        p=Path(item['path'])
        if not p.is_file() or hashlib.sha256(p.read_bytes()).hexdigest()!=item['sha256']:raise ValueError('Changed source '+k)
        g=v.extract_frames(p,tmp/str(len(fs)),interval=max(.2,item['duration']/4),edge=320)
        for f in g[:3]:fs.append(old.stamp(v.Frame(len(fs)+1,f.time,f.path)))
    if len(fs)!=30:raise ValueError('Expected 30 frames from ten sources')
    # Chronological batches with unique times, even across clip boundaries.
    out=[]
    for i,f in enumerate(fs):
        path=tmp/f'panel{i}.jpg'
        with Image.open(f.path) as im:im.crop((0,24,im.width,im.height)).save(path)
        out.append(old.stamp(v.Frame(i+1,float(i),path)))
    return out
def gate(media):
    with tempfile.TemporaryDirectory() as d:
        tmp=Path(d);g=[]
        for i in range(4):
            p=tmp/f'black{i}.jpg';Image.new('RGB',(320,180)).save(p)
            g.append(old.stamp(v.Frame(i+1,float(i),p)))
        runner=Runner(lambda _:None,cap=80,tokens=500000)
        jobs=[('caption',LITE,g,CAP),('caption',LITE,g,ALT),('verify',PRO,g,VERIFY),('verify',PRO,g,PINCH),('state',PRO,g,STATE),('compose',PRO,[],PLAN+'\n'+json.dumps(dict(captions=[],speech=[],quantities=[])))]
        outputs=runner.run(jobs)
        def contains_echo(x):
            if isinstance(x,dict):return any(contains_echo(val) for key,val in x.items() if key not in ('kind','answer','signal','direction','action'))
            if isinstance(x,list):return any(map(contains_echo,x))
            return isinstance(x,str) and (len(norm(x).split())>=3 and leak(x))
        for j,x in zip(jobs,outputs):
            print('CANARY',j[0],str(x)[:200])
            if not x or contains_echo(x) or x.get('answer')=='yes' or x.get('cue') or x.get('steps'):
                raise RuntimeError('Blank canary failed. See canary output and model access.')
        fs=panel(media,tmp)
        passed=[]
        for n in (12,8,4):
            start=len(runner.nova.calls);m=len(runner.metrics)
            rows=caption_stream(runner,fs,n)
            calls=runner.nova.calls[start:]
            rejected=sum(c['status']=='rejected' for c in calls)/max(1,len(calls))
            coverage=len(set(x['id'] for x in rows))/len(fs)
            tokens=sum(c['usage'].get('totalTokens',0) for c in calls)
            print('PANEL',n,'COVERAGE',round(coverage,3),'REJECTED',round(rejected,3),'TOKENS',tokens,'BATCHES',runner.metrics[m:])
            print('DISTINCT DESCRIPTIONS',len(distinct(rows)),'OF',len(rows))
            if len(distinct(rows))>=10 and coverage>=.95 and rejected<.05 and not any(leak(x['caption']) for x in rows):passed.append((-coverage,tokens,n))
        if not passed:raise RuntimeError('No batch size passed the live panel. Studio unchanged.')
        n=min(passed)[2];print('LIVE GATE PASSED. SIZE',n)
        return n
if __name__=='__main__':
    if not __debug__:raise SystemExit('Disable Python optimization for checks')
    name=Path('eval542.latest').read_text().strip()
    if not re.fullmatch('batch-[a-f0-9]{12}',name):raise ValueError('Invalid batch')
    with zipfile.ZipFile(Path('uploads70-'+name)/'uploads70.zip') as z:validate(z)
    previous=Path('shadow60-'+name)/'shadow60-review.zip'
    if previous.exists():
        import links71
        with zipfile.ZipFile(previous) as z:
            views=[json.loads(z.read('probe/avocado-0-'+u+'-lite.json')) for u in ('full','crop')]
            hit=links71.fingertip_track(*views)
            assert hit and hit['valid'] and abs(hit['time']-6.3)<=.5
            print('EARLIER CROP REPLAY ONLY',hit['time'],'not independent confirmation')
    media=json.loads((Path(name)/'media.json').read_text())
    n=gate(media)
    from engine71 import generate_recipe
    with zipfile.ZipFile(Path('uploads70-'+name)/'uploads70.zip') as z:
        transcript=json.loads(z.read('avocado/transcript.json'))
    raw=[]
    def report(data):raw[:]=[data]
    recipe=generate_recipe(transcript,Path(media['avocado']['path']),report,panel_size=n)
    q=recipe['evidence_summary']
    print('REAL VIDEO WITH SAVED SPEECH',q,raw[0]['usage'],raw[0]['timing_seconds'])
    print('GESTURE PROBES',[(x['kind'],x['status'],x.get('event',{}).get('time')) for x in raw[0]['pair_audit']])
    if not recipe['steps'] or q['retained_placeholders'] or not q['caption_frames'] or not any(c['stage']=='compose' and c.get('data',{}).get('steps') for c in raw[0]['calls']):
        raise RuntimeError('Live pipeline smoke failed. No switch.')
    Path(__file__).with_name('batch72.txt').write_text(str(n))
    print('RELEASE CHECKS PASSED')

from test50 import tr
import unittest,subprocess,tempfile
from pathlib import Path
import engine71 as a,perception71 as p,editor71 as ed,links71 as l
from gate71 import validate
class Client:
    def converse(self,**kw):
        assert kw['toolConfig']['toolChoice']['tool']['name']=='record'
        blocks=kw['messages'][0]['content']
        t=[float(x['text'].split()[0]) for x in blocks[1:] if 'text' in x]
        prompt=blocks[0]['text']
        if prompt in (p.CAP,p.ALT):
            d=dict(frames=[dict(t=x,activity='kneading',caption=f'Dough folded at {x} seconds') for x in t])
        elif prompt.startswith(p.PLAN):
            d=dict(title='Test',steps=[dict(action='add',instruction='Add salt.',foods=['salt'],measure=1,speech=[1],frames=[]),dict(action='mix',instruction='Stir until smooth.',foods=[],speech=[2],frames=[])],questions=[],transfers=[])
        elif prompt==p.STATE:
            d=dict(same_food=True,before=[t[0]],after=[t[-1]],cue='The batter becomes smooth.',decision='Stop when smooth')
        else:
            d=dict(answer='yes',kind='pinch',target='bowl',direction='into',source='fingers',seconds=[t[4],t[6]],signal='particles',observation='Grains fall from the fingers.')
        return dict(stopReason='tool_use',usage={'totalTokens':10,'inputTokens':8,'outputTokens':2},output=dict(message=dict(content=[dict(toolUse=dict(name='record',input=d))])))
class Test(unittest.TestCase):
    def setUp(self):
        self.fs=[p.v.Frame(i,float(i),None) for i in range(1,9)]
        self.event=dict(answer='yes',kind='pour',direction='into',target='bowl',seconds=[2.3,2.8,3.5],signal='stream',observation='Liquid moves from cup to bowl')
        self.x=dict(step=0,segment=1,t=2,past=False,kind='',target='bowl',direction='into',foods=['milk'],quantity='')
    def test_arrays(self):
        self.assertEqual(p.normalize('[{"t":1}]','caption')['frames'][0]['t'],1)
        self.assertEqual(p.normalize([self.event],'verify'),self.event)
    def test_clamp(self):
        d=p.verdict(dict(self.event,seconds=[-1,11]),self.fs)
        self.assertFalse(d['valid']);self.assertEqual(d['interval']['end'],8);self.assertEqual(d['status'],'partial')
    def test_single(self):
        self.assertEqual(p.verdict(dict(self.event,seconds=[2]),self.fs)['time'],2)
    def test_partial(self):
        d=p.verdict(dict(self.event,seconds=[None]),self.fs)
        self.assertTrue(d['observation']);self.assertFalse(d['valid'])
    def test_duplicate(self):
        _,m=p.batch_caps({'frames':[dict(t=f.time,caption='Hands turning a bowl') for f in self.fs]},self.fs)
        self.assertTrue(m['repeated'])
    def test_leak(self):
        for s in ['VISIBLE HAND ACTION, TOOL AND FOOD STATE.',p.CAP,p.PINCH,p.PLAN]:
            self.assertTrue(p.leak(s))
    def test_direction(self):
        y=p.verdict(dict(self.event,direction='out_of'),self.fs)
        self.assertEqual(l.weight(self.x,y),0)
    def test_probable(self):
        y=p.verdict(self.event,self.fs)
        self.assertEqual(l.bind([self.x],[y])[0]['status'],'probable')
    def test_controls(self):
        c=[dict(activity='chopping',seconds=t,caption='Chopping herbs') for t in [1,4,30,31,40,55]]
        starts=l.controls(c,[self.x],[],70)
        self.assertEqual(len(set(starts)),3);self.assertGreater(min(starts),22)
    def test_negation(self):
        self.assertFalse(ed.inventory(tr('Do not add a little salt.'))[0])
    def test_static(self):
        for cue in ['The pan remains the same.','The food looks consistent.','The food stays unchanged.']:
            self.assertFalse(ed.promote({'instruction':'Cook until tender.'},dict(cue=cue,same_food=True,before=[1],after=[3]),self.fs))
    def test_call_cap(self):
        r=p.Runner(lambda _:None,Client(),cap=1)
        r.run([('compose',p.PRO,[],p.PLAN)]*3)
        self.assertEqual(len(r.nova.calls),1);self.assertEqual(r.nova.budget_skipped,2)
    def test_real_decode(self):
        with tempfile.TemporaryDirectory() as tmp:
            video=Path(tmp)/'x.mp4'
            subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-f','lavfi','-i','testsrc2=duration=12:size=320x180:rate=30','-c:v','mpeg4',str(video)],check=True)
            raw=[]
            t=tr('Add a pinch of salt.','Mix until smooth.');t['duration']=12
            r=a.generate_recipe(t,video,raw.append,Client())
            self.assertEqual(r['engine_revision'],'7.2')
            self.assertEqual(raw[-1]['transfer_candidates'][0]['frames'],16)
            self.assertEqual(r['evidence_summary']['probable'],1)
            self.assertEqual(r['evidence_summary']['readiness_cues'],1)
            self.assertEqual(r['ingredients'][0]['amount'],'a pinch')
            self.assertEqual(r['evidence_summary']['unplaced_amounts'],0)
            self.assertEqual(r['evidence_summary']['retained_placeholders'],0)
if __name__=='__main__':unittest.main()

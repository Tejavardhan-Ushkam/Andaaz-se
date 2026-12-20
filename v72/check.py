import sys,os,time,subprocess,tempfile,json,threading,unittest
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from test_v25_compat import transcript
import engine42 as e
from focus35 import pair,assess
from unittest.mock import patch
class Client:
    def __init__(self,fail=False):
        self.fail=fail;self.active=self.peak=0;self.lock=threading.Lock()
    def converse(self,**kw):
        with self.lock:self.active+=1;self.peak=max(self.active,self.peak)
        c=kw['messages'][0]['content']
        time.sleep(.045 if len(c)>1 and 'ID 1;' in c[1]['text'] else .013)
        with self.lock:self.active-=1
        if self.fail and kw['modelId']==e.PRO:raise RuntimeError('denied')
        if len(c)==1:r=dict(claims=[])
        elif c[0]['text']==e.PROMPT:r=dict(tool='fingers',action='pinch',target='pan',change='finger_opening',pickup=1,over_target=3,after=5,portion='pinch')
        else:r=dict(events=[])
        return dict(usage=dict(inputTokens=123,outputTokens=44),stopReason='end_turn',output=dict(message=dict(content=[dict(text=json.dumps(r))])))
class Test(unittest.TestCase):
    def test_changes_pipeline(self):
        class ChangeClient:
            def converse(self,**kw):
                c=kw['messages'][0]['content']
                r=dict(claims=[]) if len(c)==1 else dict(events=[dict(action_type='knead',object='dough',container='bowl',appearance='unknown',frames=[1,2,3,4])],states=[dict(object='dough',state='rough dough',frames=[1]),dict(object='dough',state='smooth dough',frames=[4])])
                return dict(stopReason='end_turn',output={'message':{'content':[dict(text=json.dumps(r))]}})
        raw=[]
        r=e.generate_recipe(dict(duration=12,source='simulation',language='en',segments=[]),self.video,raw.append,ChangeClient())
        self.assertEqual(raw[-1]['quality']['visible_changes'],1,r['steps'])
        self.assertIn('smooth',r['steps'][0]['visual_cue'])
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory();cls.root=Path(cls.tmp.name)
        cls.video=cls.root/'test.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25','-t','12','-threads','1',str(cls.video)],check=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def pipeline(self,fail=False,cache=None):
        raw=[]
        with patch.object(e,'workers',return_value=2):
            r=e.generate_recipe(transcript('थोड़ा सा नमक डालें'),self.video,raw.append,Client(fail),cache=cache)
        return r,raw[-1]
    def test_joined_pipeline(self):
        def seg(text,start):
            words=[dict(word=w,start=start+i*.25,end=start+(i+1)*.25,probability=.96) for i,w in enumerate(text.split())]
            return dict(text=text,words=words,start_seconds=start,end_seconds=words[-1]["end"],avg_logprob=-.1,no_speech_prob=.01)
        tr=dict(language="en",source="simulation",duration=12,segments=[seg("season it with just",4),seg("a little salt. Give it a stir.",5)])
        raw=[]
        r=e.generate_recipe(tr,self.video,raw.append,Client())
        self.assertEqual(r["engine_revision"],"4.2")
        self.assertTrue(any(x["name"]=="salt" and x.get("quantity_source")=="visual_estimate" for x in r["ingredients"]),r["ingredients"])
    def test_pinch(self):
        r,d=self.pipeline()
        print(r['steps'][0]['instruction'],d['quality'])
        self.assertIn('pinch',r['steps'][0]['instruction'])
        self.assertEqual(d['quality']['completed_pairs'],1)
    def test_failure(self):
        r,d=self.pipeline(True)
        self.assertEqual(d['rejected_calls'],1);self.assertNotIn('pinch',r['steps'][0]['instruction'])
    def test_cache(self):
        cache={};r,d=self.pipeline(cache=cache);s,x=self.pipeline(cache=cache)
        self.assertEqual(r,s);self.assertEqual(x['new_calls'],0)
    def test_seek(self):
        g=e.burst(self.video,self.root/'test',6.1,4.6,0)
        self.assertEqual(len(g),8);self.assertTrue(6.1<=g[0].time<6.2 and 9.9<g[-1].time<10.7)
    def test_order(self):
        c=Client();nova=e.v.Nova(lambda _:None,c)
        jobs=[('visual',e.v.MODEL,[e.v.Frame(i,i,self.video)],200,'test') for i in range(1,6)]
        nova.MAX_IMAGES=3
        e.batch(nova,jobs,2)
        self.assertEqual(c.peak,2);self.assertEqual([x['frames'][0]['id'] for x in nova.calls],[1,2,3])
        self.assertEqual(nova.input,369);self.assertEqual(nova.budget_skipped,2)
    def test_limits(self):
        for name in ('MAX_CALLS','OUTPUT_LIMIT','INPUT_SOFT_LIMIT'):
            nova=e.v.Nova(lambda _:None,Client());setattr(nova,name,0)
            e.batch(nova,[('visual',e.v.MODEL,[],200,'test')]*2,2)
            self.assertEqual(nova.fresh,0)
    def test_water(self):
        s=lambda t:dict(action_type='add',start=t,end=t+1,instruction='Add a little more water.')
        r=e.condense(dict(steps=[s(19),s(60),s(86),dict(instruction='The dough was made.')]))
        self.assertEqual(len(r['steps']),1);self.assertEqual(len(r['steps'][0]['repeat_steps']),2)
    def test_measures(self):
        s=dict(action_type='add',instruction='Add 1 teaspoon of salt.')
        self.assertEqual(len(e.condense(dict(steps=[s,s]))['steps']),2)
    def test_conflict(self):
        r=dict(tool='fingers',action='knead',target='mixing_bowl')
        self.assertEqual(pair(r,dict(r,action='drop'),0,2)[0],'conflict')
    def test_partial(self):
        r=dict(tool='spoon',action='tip',target='pan',frames=[1,8,None],decision='candidate')
        self.assertIsNone(pair(r,r,0,2)[1])
    def test_half(self):
        self.assertEqual(assess(dict(tool='spoon',target='pan',action='drop',change='falling',portion='half',before=1,release=3,after=6))[1],'half')
    def test_schedule(self):
        windows=e.schedule([dict(action_type='add',ingredient='salt',time=i*10) for i in range(20)],[],200)
        self.assertEqual(len(windows),3)
    def test_soft(self):
        c=dict(id=1,time=1.5,action_type='add',ingredient='water')
        s=dict(action_type='add',audio_evidence=[dict(id=1)])
        g=[e.v.Frame(1,0,None),e.v.Frame(2,3,None)]
        e.soft_links(dict(steps=[s]),[c],[g],[dict(tool='bowl',action='pour',target='mixing_bowl')],[],[])
        self.assertTrue(s['movement_candidate']['timing_only']);self.assertNotIn('gesture_review',s)
    def test_parallel_speed(self):
        jobs=[('visual',e.v.MODEL,[e.v.Frame(i,i,self.video)],200,'test') for i in range(1,7)]
        for n in (1,2):
            nova=e.v.Nova(lambda _:None,Client());tick=time.monotonic()
            e.batch(nova,jobs,n)
            print('Mock request workers',n,'seconds',round(time.monotonic()-tick,3))
            self.assertEqual(nova.fresh,6)
    def test_escalate(self):
        r=dict(decision='missing ordered phases',tool='bowl',action='pour')
        g=[e.v.Frame(1,1,None),e.v.Frame(2,5,None)]
        self.assertEqual(e.review_indices([r]*3,[g]*3,[dict(time=2,action_type='add',ingredient='water')]),[0,1])
        self.assertEqual(e.review_indices([r],[g],[]),[])
    def test_partial_review(self):
        b=dict(tool='spoon',target='pan',action='pour',decision='candidate',frames=[1,2,4],portion_candidate='half')
        a=dict(b,decision='missing ordered phases',frames=[1,8,None])
        status,g=pair(a,b,0,list(range(8)))
        self.assertEqual(status,'partial');self.assertIsNone(g['portion'])
    def test_dough(self):
        rows=['Start with the flour in the bowl.','Add a little water and mix it into the flour.','Add a little more water.','Look, it is mixing well among itself.','Add a little more water.','Look, it is coming together now.','We will take a little more water with one hand and add it.','Look, we need to do this well.','Knead until the dough feels soft.','Add the water a little at a time.','Make the dough.']
        data=dict(steps=[dict(start=i,end=i+1,instruction=x,action_type='knead' if i==8 else 'other',visual_cue='Watch how the cook tilts the bowl.' if i in (1,4) else None) for i,x in enumerate(rows)])
        r=e.polish(e.condense(e.clean(data)))
        self.assertEqual(len(r['steps']),5)
        self.assertEqual(len(r['steps'][2]['repeat_steps']),2)
        self.assertIn('coming together',str(r))
    def test_retain(self):
        s=dict(instruction='Add a little salt and stir well.',action_type='add')
        self.assertEqual(e.clean(dict(steps=[s]))['steps'],[s])
    def test_spoken(self):
        tr=transcript("a pinch of salt. I'm going to give this a quick stir. I'm going to set it aside. And next,")
        for w in tr['segments'][0]['words']:
            w['start']+=5.32;w['end']+=5.32
        tr['segments'][0].update(start_seconds=5.32,end_seconds=11.06)
        tr['segments'].insert(0,dict(text="of olive oil. It's going to add a little bit of creaminess and we're going to season it with just",start_seconds=0,end_seconds=5.32))
        class NoGestures(Client):
            def converse(self,**kw):
                c=kw['messages'][0]['content']
                r={'claims':[]} if len(c)==1 else {'events':[dict(action_type='mix',object='mixture',container='bowl',appearance='pale mixture',frames=[6,7,8])]} if 'ID' in c[1]['text'] else {'tool':'unknown','action':'unknown'}
                return dict(stopReason='end_turn',output={'message':{'content':[dict(text=json.dumps(r))]}})
        raw=[]
        r=e.generate_recipe(tr,self.video,raw.append,NoGestures())
        print('Spoken amount regression',[(x['name'],x.get('amount')) for x in r['ingredients']],[s['instruction'] for s in r['steps']])
        self.assertEqual(raw[-1]['quality']['focus_windows'],1)
        self.assertIn('Set it aside.',r['steps'][-1]['instruction'])
        self.assertTrue(any(x['name']=='salt' and 'pinch' in (x.get('amount') or '').lower() for x in r['ingredients']))
        self.assertTrue(any(x['name']=='olive oil' and not x.get('amount') for x in r['ingredients']))
        self.assertTrue(any('pinch' in x['instruction'] for x in r['steps']))
    def test_do_not(self):
        for text in ('do not add a pinch of salt','skip a pinch of salt','add half a pinch of salt','a little bit of creaminess'):
            self.assertFalse(e.spoken37.recover(transcript(text),[]))
    def test_languages(self):
        for text in ('एक चुटकी नमक','చిటికెడు ఉప్పు','sprinkle a pinch of salt'):
            self.assertEqual(e.spoken37.recover(transcript(text),[])[0]['ingredient'],'salt')
    def test_low_memory(self):
        with patch.object(Path,'read_text',return_value='MemAvailable: 12000 kB'):self.assertEqual(e.workers(),1)
if __name__=='__main__':unittest.main()

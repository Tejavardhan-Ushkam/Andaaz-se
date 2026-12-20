from test50 import tr,step
import engine70 as a
from pathlib import Path
import json,re,tempfile,subprocess,unittest
class Fake:
    deny=False
    def converse(self,**kw):
        if self.deny and kw['modelId']==a.PRO:
            ex=RuntimeError()
            ex.response={'Error':{'Code':'AccessDeniedException'}}
            raise ex
        b=kw['messages'][0]['content']
        p=b[0]['text']
        ts=[float(x['text'].split('video time ')[1].split()[0]) for x in b[1:] if 'text' in x]
        if p==a.CAP:
            d={'frames':[dict(seconds=t,caption='food in the pan',activity='mix') for t in ts]}
        elif p==a.VERIFY:
            d=dict(answer='yes' if ts[0]<4 else 'no',kind='pinch',target='pan',seconds=ts[4],signal='particles' if ts[0]<4 else 'none',observation='Fingers open over pan.' if ts[0]<4 else 'Stirring.')
        elif p==a.STATE:d={'same_food':True,'from':ts[0],'to':ts[-1],'cue':'The sauce thickens.'}
        else:
            assert len(b)==1
            d=dict(title='Seasoning',steps=[step('add','Add salt.',[1],[1,20000],foods=['salt'],measure=1),step('stir','Stir until thick.',[2],[])])
        return dict(stopReason='end_turn',usage={},output=dict(message=dict(content=[dict(text=json.dumps(d))])))
class Test(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.path=Path(cls.tmp.name)/'test.mp4'
        subprocess.run(['ffmpeg','-nostdin','-loglevel','error','-f','lavfi','-i','testsrc2=duration=12:size=320x180:rate=20','-c:v','mpeg4',str(cls.path)],check=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def pipeline(self,text='Add a pinch of salt.',deny=False,supported=1):
        fake=Fake();fake.deny=deny
        data=tr(text,'Stir until thick.');data['duration']=12
        r=a.generate_recipe(data,self.path,lambda raw:setattr(self,'raw',raw),fake)
        json.dumps(self.raw);json.dumps(r)
        self.assertEqual(r['engine_revision'],'7.0')
        self.assertEqual(self.raw['quality']['supported'],supported)
        self.assertEqual(self.raw['quality']['readiness_cues'],1)
        return r
    def test_pipeline(self):self.pipeline()
    def test_denial(self):self.pipeline(deny=True);self.assertGreater(self.raw['rejected_calls'],0)
    def test_numeric(self):
        r=self.pipeline('Add one teaspoon of salt.',supported=0)
        self.assertIn('teaspoon',r['ingredients'][0]['amount'])
    def test_vague(self):
        r=self.pipeline('Add a little salt.')
        self.assertEqual(r['ingredients'][0]['quantity_source'],'visual_estimate')
    def test_no_transfer(self):
        self.assertFalse(a.grade(dict(answer='no',kind='drop',seconds=1,signal='new_piece',observation='Cutting'),[a.v.Frame(1,1,None)])['valid'])
    def test_bad_time(self):
        g=a.grade(dict(answer='yes',kind='drop',seconds=55,observation='Preparing'),[a.v.Frame(1,1,None)])
        self.assertFalse(g['valid']);self.assertEqual(g['observation'],'Preparing')
    def test_order(self):
        s=dict(t=1,past=False,kind='',target='',foods=[])
        y=dict(valid=True,contrast=True,time=2,kind='pour',target='pan')
        l=a.match([s,dict(s,t=26)],[dict(y,time=27),y,dict(y,time=2.1)])
        self.assertEqual([x['lag'] for x in l],[1,1])
    def test_decoy(self):
        s=dict(t=1,past=False,kind='',target='',foods=[])
        y=dict(valid=True,contrast=False,time=2,kind='pour',target='pan')
        self.assertEqual(a.match([s],[y])[0]['status'],'probable')
        self.assertEqual(a.match([dict(s,kind='pinch')],[y])[0]['status'],'speech_only')
if __name__=='__main__':unittest.main()

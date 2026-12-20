import sys,unittest,json,subprocess,tempfile,copy
from pathlib import Path
sys.path.append(str(Path(__file__).resolve().parent.parent))
from test_v25_compat import transcript
import engine53 as e, timeline as t, measures as m
from motion40 import normalize
F=[e.v.Frame(i,i*.5,None) for i in range(1,19)]
def tr(*texts):
    data=transcript(texts[0]);data['segments']=[]
    for i,text in enumerate(texts):
        s=transcript(text)['segments'][0]
        for w in s['words']:w['start']+=5*i;w['end']+=5*i
        s['start_seconds']+=5*i;s['end_seconds']+=5*i
        data['segments'].append(s)
    data['duration']=len(texts)*6+6
    return data
def step(act,txt,a=None,f=None,**extra):
    return dict(action=act,instruction=txt,speech=a or [],frames=f or [],**extra)
def build(data,*steps):
    return t.build(dict(steps=list(steps)),data,F,*m.ledger(data))[0]
class Test(unittest.TestCase):
    def test_time(self):
        r=build(tr('Stir.','This in. We are gonna let this cook about an additional three minutes.'),step('mix','Stir.',[1]))
        self.assertEqual(r['steps'][-1]['instruction'],'Cook for about an additional three minutes.')
    def test_conditional_time(self):
        for text in ('Do not fry for two minutes.','Bake for three minutes or until set.','Chill for five minutes if needed.'):
            self.assertEqual(len(build(tr('Stir.',text),step('mix','Stir.',[1]))['steps']),1)
    def test_bad_plan(self):
        for text in ('[]','{}','[1,2,','unrelated text'):
            with self.assertRaises(ValueError):t.parse(text)
    def test_recap_without_q(self):
        data=tr('two tablespoons of chili powder',"one tablespoon of cumin. That's",'two tablespoons of chili powder, one tablespoon of cumin.')
        r=build(data,step('add','',[1],measure=1),step('add','',[2],measure=2), step('add','Add cumin.',[3],foods=['cumin']))
        self.assertEqual(len(r['steps']),2)
    def test_new_food(self):
        for amount in ('1/2 teaspoon','2.5 teaspoons','one tablespoon','a little'):
            r=build(tr('Add '+amount+' of smoked paprika.'),step('add','Add smoked paprika.',[1],foods=['smoked paprika']))
            self.assertEqual(r['ingredients'][0]['amount'],amount.replace('one','1'))
    def test_visual_only(self):
        r=build(dict(segments=[]),step('whisk','Whisk the batter.',[],[2,4]))
        self.assertFalse(r['speech_detected'])
    def test_mixed(self):
        r=build(tr('add one tablespoon of sugar','add sugar again'),step('add','',[1],measure=1),step('add','Add sugar again.',[2],foods=['sugar']))
        self.assertIsNone(r['ingredients'][0]['amount'])
    def test_timing(self):
        r=build(tr('mix'),step('mix','Mix.',[1],[16,17]))
        self.assertEqual(r['steps'][0]['audio_evidence_status'],'narration_only_context')
    def test_A(self):
        data=tr("cumin and turmeric if you'd like of course you can use your favorite curry","powder we're going to add some salt at this stage")
        r=build(data,step('tip','Tip the spices into the pan.',[1],[2,3],foods=['cumin','turmeric']),step('add','',[2],measure=1))
        self.assertEqual(len(r['steps']),2)
        self.assertEqual(r['steps'][1]['instruction'],'Add a little salt.')
    def test_B(self):
        data=tr('take two tablespoons of chili powder.',"put in one tablespoon of cumin. That's",'two tablespoons of chili powder, one tablespoon of cumin. We are going to add','this in. Let this cook about an additional three minutes.')
        self.assertEqual(m.ledger(data)[1],[3])
        r=build(data,step('add','',[1],measure=1), step('add','',[2],measure=2), step('add','',[3],measure=2),step('cook','Cook for about an additional three minutes.',[4]))
        self.assertEqual([i['amount'] for i in r['ingredients']],['2 tablespoons','1 tablespoon'])
        self.assertEqual(len(r['steps']),3)
    def test_C(self):
        r=build(tr('stir'),step('pour','Pour in the liquid.',[],[1,2]),step('stir','Stir the sauce.',[1],[3,8],cue='The sauce thickens.',before=3,after=8))
        self.assertEqual(len(r['steps'][1]['change_evidence']),2)
    def test_D(self):
        r=build(tr('Place in a bag.','Use a meat tenderizer.'),step('pound','Pound the meat in the bag.',[2],[3,4]))
        self.assertEqual(r['steps'][0]['action_type'],'pound')
    def test_other(self):
        for a in 'blanch bloom baste strain steam chill grate drain sift knead whisk fold deglaze caramelize marinate ferment temper roll rest shape puree roast sear brush peel'.split():
            self.assertEqual(build(tr(''),step(a,a.title()+' it.',[],[2,3]))['steps'][0]['action_type'],a)
    def test_invalid(self):
        for row in [step('mix','Mix.',[99]),step('mix','Mix.',[],[1]),step('mix','Mix.',[],[True,2]),step('add','',[1],measure=4),step('cook','Cook for 3 hours.',[1]),step('add','Add a pinch of salt.',[1]),step('check','It is safe to eat.',[1])]:
            with self.assertRaises(ValueError):build(tr('mix'),row)
    def test_negation(self):
        self.assertFalse(m.ledger(tr('Do not add one teaspoon of salt.'))[0])
    def test_order(self):
        self.assertEqual([m.amount(x) for x in m.ledger(tr('one teaspoon of turmeric, two tablespoons of oil'))[0]],['1 teaspoon','2 tablespoons'])
    def test_repeats(self):
        r=build(tr('add one teaspoon of salt','add one teaspoon of salt again'),step('add','',[1],measure=1),step('add','',[2],measure=2))
        self.assertEqual(len(r['steps']),2);self.assertIsNone(r['ingredients'][0]['amount'])
    def test_cross(self):
        with self.assertRaises(ValueError):build(tr('Add one teaspoon of salt'),step('add','',[1],foods=['sugar'],measure=1))
    def test_reverse(self):
        self.assertFalse(build(tr('stir'),step('mix','Stir.',[1],[1,2],before=2,after=1,cue='It thickens.'))['steps'][0]['visual_cue'])
    def test_fraction(self):
        for frac in ['1/2','1.5','½']:self.assertFalse(m.ledger(tr('add '+frac+' teaspoon of salt'))[0])
    def test_indic(self):
        for text in ['थोड़ा सा नमक डालें','కొంచెం ఉప్పు వేయండి']:
            self.assertEqual(m.ledger(tr(text))[0][0]['ingredient'],'salt')
    def test_shapes(self):
        r=normalize(dict(stopReason='end_turn',text=json.dumps([dict(tool='plate',action='tip',target='wok',frames=[1,3,6],change='particles')])))
        self.assertEqual(r['decision'],'candidate');self.assertIsNone(r['portion_candidate'])
    def test_pipeline(self):
        class Mock:
            def converse(self,**kw):
                content=kw['messages'][0]['content']
                if content[0]['text']==e.PROMPT:
                    obj=dict(tool='fingers',action='pinch',target='pan',pickup=1,over_target=4,after=6,portion='pinch',change='finger_opening')
                else:obj=dict(title='Seasoning',steps=[step('add','Add salt.',[1],[1,2],measure=1)])
                return dict(stopReason='end_turn',output=dict(message=dict(content=[dict(text=json.dumps(obj))])),usage=dict(inputTokens=12,outputTokens=22))
        with tempfile.TemporaryDirectory() as tmp:
            p=Path(tmp)/'test.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25','-t','12','-threads','1',str(p)],check=True)
            cache={};raw=[]
            for i in range(2):
                r=e.generate_recipe(tr('Add a little salt'),p,raw.append,Mock(),cache)
                self.assertEqual(r['steps'][0]['instruction'],'Add a pinch of salt.')
                self.assertEqual(raw[-1]['new_calls'],3 if i==0 else 0)
                json.dumps(r,allow_nan=False)
if __name__=='__main__':unittest.main()

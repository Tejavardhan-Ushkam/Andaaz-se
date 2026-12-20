from test50 import tr,step,e,t,F,m,build
import tempfile,json,unittest,subprocess
from pathlib import Path
import integrated as z

def view():
    return dict(events=[dict(action_type='mix',object='mixture',container='pan',appearance='unknown',frames=[5,6,7,8])],
        states=[dict(state='loose mixture',object='mixture',frames=[5,6]),dict(state='thick mixture',object='mixture',frames=[7,8])])

class Client:
    def __init__(self,fail=False,half=False):self.fail=fail;self.half=half
    def converse(self,**kw):
        p=kw['messages'][0]['content'][0]['text']
        if p==e.PROMPT:
            value=dict(tool='fingers',action='pinch',target='pan',pickup=1,over_target=4,after=6,portion='pinch',change='finger_opening')
            if self.half:value.update(tool='spoon',action='tip',change='falling',portion='half',handle_visible=True,loaded_rim_visible=True)
        elif p.startswith('You are viewing'):
            if self.fail:raise RuntimeError('model unavailable')
            value=view()
        else:
            value=dict(steps=[step('add','Add salt.',[1],[1,2],measure=1),step('stir','Stir.',[],[5,6,7,8])])
        return dict(stopReason='end_turn',output=dict(message=dict(content=[dict(text=json.dumps(value))])),usage={})

class Integration(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.tmp=tempfile.TemporaryDirectory()
        cls.file=Path(cls.tmp.name)/'clip.mp4'
        subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25','-t','12','-threads','1',str(cls.file)],check=True)
    @classmethod
    def tearDownClass(cls):cls.tmp.cleanup()
    def pipeline(self,words='Add a little salt',**opts):
        raw=[]
        r=e.generate_recipe(tr(words),self.file,raw.append,Client(**opts))
        self.assertEqual(r['engine_revision'],'5.4.2')
        json.dumps([r,raw[-1]],allow_nan=False)
        return r,raw[-1]
    def test_joint(self):
        r,d=self.pipeline()
        self.assertEqual(r['steps'][0]['instruction'],'Add a pinch of salt.')
        self.assertEqual(d['state_review'][0]['status'],'transition')
        self.assertEqual(d['quality']['visible_changes'],1)
        self.assertIn('runny',r['steps'][1]['visual_cue'])
    def test_failure(self):
        r,d=self.pipeline(fail=True)
        self.assertEqual(r['ingredients'][0]['quantity_source'],'visual_estimate')
        self.assertFalse(r['steps'][1]['visual_cue'])
        self.assertEqual(r['coverage_status'],'partial_review')
    def test_half(self):
        r,d=self.pipeline('थोड़ी सी हल्दी डालें',half=True)
        self.assertIn('half a spoonful',r['steps'][0]['instruction'])
        self.assertNotIn('teaspoon',r['steps'][0]['instruction'])
    def test_specified(self):
        r,d=self.pipeline('Add one teaspoon of salt')
        self.assertEqual(r['steps'][0]['instruction'],'Add 1 teaspoon of salt.')
    def test_telugu(self):
        r,d=self.pipeline('కొంచెం ఉప్పు వేయండి')
        self.assertIn('pinch',r['steps'][0]['instruction'])
    def test_conflicting(self):
        r=build(tr('Stir'),step('mix','Stir.',[],[5,6,7,8]))
        d=view()
        d['events'].append(dict(action_type='add',object='powder',container='pan',appearance='unknown',frames=[6,7]))
        self.assertEqual(z.attach(r,0,F,d),'overlapping action')
        self.assertFalse(r['steps'][0]['visual_cue'])
    def test_boundary(self):
        d=tr("of olive oil. Season it with just","a pinch of salt. I'm going to give this a quick stir. I'm going to set it aside.")
        d['segments'][0]['end_seconds']=5
        r,c,_=t.build(dict(steps=[step('mix','Stir.',[2],[11,12])]),d,F,*m.ledger(d))
        r=z.prepare(r,d,c)
        self.assertEqual({a['name'] for a in r['ingredients']},{'olive oil','salt'})
        self.assertIn('Set it aside',r['steps'][-1]['instruction'])
    def test_fold(self):
        r=dict(steps=[dict(instruction='Add a little water.',action_type='add',start=i,end=i+.5,visual_cue=None) for i in (1,3)],v34_audit=[])
        self.assertEqual(z.finish(r)['steps'][0]['replay_times'],[1,3])
    def test_timeline_failure(self):
        class Offline:
            def converse(self,**kw):raise RuntimeError()
        raw=[]
        r=e.generate_recipe(tr('Add one teaspoon of salt'),self.file,raw.append,Offline())
        self.assertEqual(r['steps'][0]['instruction'],'Add 1 teaspoon of salt.')
        self.assertEqual(r['coverage_status'],'partial_review')
        self.assertEqual(len(raw[-1]['calls']),1)
        with self.assertRaises(ValueError):
            e.generate_recipe(tr('Hello everybody'),self.file,raw.append,Offline())
    def test_unrelated_initial_ingredient(self):
        d=tr('If you like, add mustard.','Stir.')
        r=z.prepare(build(d,step('mix','Stir.',[2])),d,[])
        self.assertFalse(r['ingredients'])
    def test_unverified_spoon(self):
        from focus35 import merge
        d=tr('Add one teaspoon of salt')
        r,c,_=t.build(dict(steps=[step('add','Add salt.',[1],measure=1)]),d,F,*m.ledger(d))
        a=dict(tool='spoon',action='tip',target='pan',decision='candidate',frames=[1,3,5],portion_candidate=None)
        r=merge(r,{'speech_claims':c},[(a,a,0,[i*.3 for i in range(8)])])
        self.assertFalse(r['steps'][0].get('gesture_review'))
        self.assertIn('unverified',r['v34_audit'][0]['status'])
    def test_preserve_replay(self):
        r=dict(steps=[dict(action_type='add',instruction='Add a little water.',start=i,end=i+.5,gesture_review={'time':i}) for i in (1,3)],v34_audit=[{'step':2}])
        self.assertEqual(len(z.finish(r)['steps']),2)
if __name__=='__main__':unittest.main()

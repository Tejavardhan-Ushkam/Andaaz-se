import sys,unittest,json
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
import engine42 as e
import refine42 as f
from focus35 import merge
from views_test import T
class Extra(unittest.TestCase):
    def test_duplicate(self):
        s=dict(instruction='Stir.',action_type='mix',start=0,end=1,audio_evidence=[dict(id=4)])
        self.assertEqual(len(f.dedupe(dict(steps=[dict(s),dict(s)]))['steps']),1)
        self.assertEqual(len(f.dedupe(dict(steps=[dict(s),dict(s,start=4,end=5)]))['steps']),2)
        a=dict(s,instruction='Add salt.',action_type='add')
        self.assertEqual(len(f.dedupe(dict(steps=[dict(a),dict(a)]))['steps']),2)
    def test_indic(self):
        def seg(start,text):
            w=[dict(word=x,start=start+i*.25,end=start+(i+1)*.25,probability=.95) for i,x in enumerate(text.split())]
            return dict(words=w,start_seconds=start,end_seconds=w[-1]['end'],text=text)
        for q,t in [('थोड़ा सा','नमक डालें। अब मिलाएं'),('కొంచెం','ఉప్పు వేయండి')]:
            a=seg(4,q)
            b=seg(a['end_seconds'],t)
            tr={'segments':[a,b]}
            hits=e.split41.indic(tr,[])
            self.assertEqual(hits[0]['ingredient'],'salt')
            self.assertEqual(hits[0]['time'],b['start_seconds']+.125)
            self.assertFalse(hits[0]['requires_transfer'])
            self.assertEqual(e.split41.indic(tr,hits),hits)
            b['words'][0]['probability']=.33
            self.assertFalse(e.split41.indic(tr,[]))
    def setUp(self):
        self.event=dict(object='dough',container='bowl',action_type='knead',start=0,end=9,frames=[e.v.Frame(i,i*2,None) for i in range(1,5)])
        self.s=dict(action_type='knead',start=0,end=9,support_frame_ids=[1,2,3,4],instruction='Knead the dough.')
        self.states=e.ev.validate_states([dict(object='dough',state=label,frames=[i]) for i,label in [(1,'rough dough'),(4,'smooth dough')]],self.event['frames'])
        self.sp=dict(tool='spoon',target='mixing_bowl',action='tip',decision='candidate',frames=[1,4,7],portion_candidate=None)
        self.c=dict(time=5.9,kind='vague',ingredient='turmeric',id=2,action_type='add',time_quality='word',quantity_confidence='supported')
    def attach(self):
        return f.attach(dict(steps=[self.s]),[self.event],self.states)
    def test_state(self):
        self.assertEqual(len(self.attach()),1)
        self.assertEqual(self.s['change_evidence'][1]['frames'][0]['frame_id'],4)
    def test_wrong_vessel(self):
        self.event['container']='unknown'
        self.assertFalse(self.attach())
    def test_reverse(self):
        self.states[0]['state'],self.states[1]['state']='smooth dough','rough dough'
        self.assertFalse(self.attach())
    def test_wrong_food(self):
        self.states[1]['object']='mixture'
        self.assertFalse(self.attach())
    def test_missing_support(self):
        self.s['support_frame_ids']=[99]
        self.assertFalse(self.attach())
    def test_interruption(self):
        self.assertFalse(f.attach(dict(steps=[self.s]),[self.event,dict(self.event,start=4,end=5,action_type='add')],self.states))
    def test_single_state(self):
        self.states.pop()
        self.assertFalse(self.attach())
    def test_zoom(self):
        self.assertTrue(f.zoom_needed(self.sp,self.sp,None,[self.c],T))
        self.assertFalse(f.zoom_needed(self.sp,self.sp,None,[dict(self.c,kind='explicit')],T))
        self.assertFalse(f.zoom_needed(self.sp,self.sp,None,[self.c,self.c],T))
    def paired(self,p,q):
        row=dict(start=5.32,instruction='Add a little turmeric.',audio_evidence=[dict(id=2)],action_type='add',visual_cue='The mixture looks thick.',readiness_evidence=[{'state':'thick mixture'}])
        r=dict(steps=[row],ingredients=[dict(name='turmeric',amount='A little',quantity_source='speech_vague')])
        return merge(r,dict(speech_claims=[self.c]),[(dict(self.sp,portion_candidate=p),dict(self.sp,portion_candidate=q),T[0],T)])
    def test_spoon(self):
        r=self.paired('half','half')
        self.assertEqual(r['steps'][0]['instruction'],'Add about half a spoonful of turmeric.')
        self.assertIn('thick',r['steps'][0]['visual_cue'])
        self.assertEqual(r['ingredients'][0]['quantity_source'],'visual_estimate')
    def test_disagreement(self):
        self.assertEqual(self.paired('half','level')['ingredients'][0]['amount'],'A little')
    def test_explicit(self):
        self.c['kind']='explicit'
        self.assertIsNone(self.paired('half','half')['steps'][0]['gesture_review']['amount_hint'])
    def test_questions(self):
        q='How much salt is needed in total?'
        r=dict(questions=[q,q],steps=[],ingredients=[dict(name='salt',amount='one teaspoon',quantity_source='speech',quantity_confidence='supported')])
        self.assertEqual(f.edit(r)['questions'],[])
if __name__=='__main__':unittest.main()

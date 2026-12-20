from test50 import tr,step,build
import roles,unittest,focus35
from unittest.mock import patch
from engine42 import schedule
def sample(gap=4.35,phrase='turning the stove on putting',next_text="oil in the pan we'll"):
    d=tr(phrase,next_text)
    d['segments'][0].update(start_seconds=50.11,end_seconds=57.72-gap)
    d['segments'][1].update(start_seconds=57.72,end_seconds=59.6)
    s=dict(start=66.,instruction='Pour oil into the pan.',action_type='add',audio_evidence=[])
    return d,s
class Test(unittest.TestCase):
    def window(self,*args):
        d,s=sample(*args)
        return schedule([],roles.anchors([s],d),198)[0][0]
    def test_actual(self):self.assertEqual(self.window(),58.2)
    def test_pause(self):self.assertEqual(self.window(10),58.2)
    def test_limit(self):self.assertEqual(self.window(10.1),64.78)
    def test_negation(self):self.assertEqual(self.window(7,'never adding'),64.78)
    def test_storage(self):self.assertEqual(self.window(4,'putting','oil back in the cabinet'),64.78)
    def test_vessel(self):self.assertEqual(self.window(4,'putting','oil in the bowl'),64.78)
    def test_ingredient(self):self.assertEqual(self.window(6,'adding','salt in the pan'),64.78)
    def test_competing(self):
        d,s=sample()
        self.assertFalse(roles.search_links([s,dict(s,start=61)],[s],d,[])[0])
    def test_measured_lag(self):
        d=tr('Add a little salt.')
        s=build(d,step('add','Add salt.',[1],[18],measure=1))['steps'][0]
        links,extras=roles.search_links([s],[],d,[])
        self.assertEqual(extras,[9])
        self.assertFalse(s['visual_frames'])
        g=dict(time=9,tool='spoon',portion='heaped',target='pan')
        with patch.object(focus35,'pair',return_value=('candidate',g)):
            r=focus35.merge(dict(steps=[s]),dict(speech_claims=[],search_links=links),[({},{},7.45,[])])
        self.assertEqual(r['v34_audit'][0]['status'],'delayed replay only')
        self.assertNotIn('gesture_review',r['steps'][0])
    def test_match(self):
        d,s=sample()
        links,_=roles.search_links([s],[s],d,[])
        g=dict(time=60,tool='spoon',portion='heaped',target='pan')
        with patch.object(focus35,'pair',return_value=('candidate',g)):
            r=focus35.merge(dict(steps=[s]),dict(speech_claims=[],search_links=links),[({},{},58.2,[])])
        rev=r['steps'][0]['gesture_review']
        self.assertIsNone(rev['portion'])
        self.assertIsNone(rev['amount_hint'])
        self.assertEqual(s['start'],66)
    def test_delayed_frame(self):
        d,s=sample()
        s['_probe']=76
        links,extras=roles.search_links([s],[],d,[])
        self.assertEqual(extras,[76])
        self.assertEqual(roles.linked_step(links,[s],76,'pan'),0)
        self.assertIsNone(roles.linked_step(links,[s],76,'mixing_bowl'))
if __name__=='__main__':unittest.main()

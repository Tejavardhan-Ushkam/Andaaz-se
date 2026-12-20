from test50 import F,tr,build,step
from motion40 import normalize
from integrated import attach
import json,unittest
def obs(**kw):
    d=dict(tool='spoon',action='pour',pickup=2,over_target=4,after=8,target='pan',portion='heaped',change='particles')
    return normalize(dict(stopReason='end_turn',text=json.dumps(dict(d,**kw))))
def state(verb='stirfry',obj='food pieces',ids=None,container='pan'):
    r=build(tr('Stir.'),step(verb,'Stir-fry chicken.',[],[6,8,9,11,13,15,16,18]))
    event=dict(action_type='mix',object='food pieces',container=container,frames=[6,18])
    st=dict(state='food pieces separated',object=obj,frames=ids or [6,18])
    return attach(r,0,F,dict(events=[event],states=[st])),r['steps'][0]
class T(unittest.TestCase):
    def test_unseen_handle(self):self.assertIsNone(obs()['portion_candidate'])
    def test_hidden_rim(self):self.assertIsNone(obs(handle_visible=True)['portion_candidate'])
    def test_visible(self):self.assertEqual(obs(handle_visible=True,loaded_rim_visible=True)['portion_candidate'],'heaped')
    def test_plate(self):self.assertIsNone(obs(tool='plate',handle_visible=True,loaded_rim_visible=True)['portion_candidate'])
    def test_mix(self):
        status,s=state()
        self.assertEqual(status,'state')
        self.assertIn('separated',s['visual_cue'])
        self.assertNotIn('change_evidence',s)
    def test_bowl(self):self.assertEqual(state(container='bowl')[0],'no compatible process')
    def test_mismatch(self):self.assertEqual(state(obj='mixture')[0],'no matching state')
    def test_broad(self):self.assertEqual(state('mix','mixture',list(range(12,19)))[0],'state spans too many frames')
if __name__=='__main__':unittest.main()

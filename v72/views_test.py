import sys,json,unittest,tempfile
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parent.parent))
from motion40 import normalize,unify,region,np,crops,v,encode
from focus35 import merge
T=[4.63,5.047,5.464,5.881,6.298,6.715,7.132,7.549]
def row(**kwargs):
    x=dict(tool='fingers',action='pinch',target='other',pickup=3,over_target=5,after=6,portion='pinch',change='particles')
    x.update(kwargs)
    return normalize(dict(stopReason='end_turn',text=json.dumps(x)))
A=row(tool='spoon',action='pour',target='mixing_bowl',pickup=None,over_target='Frame 3',after='Frame 8',portion='unknown',change='stream')
B=row(target='mixing_bowl',over_target=4,after=5,change='finger_opening')
C=row(after=8);D=row()
class Views(unittest.TestCase):
    def test_real_output(self):
        match=unify([A,B],[C,D],T)
        recipe=dict(steps=[dict(start=5.32,instruction='Add a pinch of salt.',audio_evidence=[dict(id=2)],action_type='add')],ingredients=[dict(name='salt',amount='A pinch',quantity_source='speech')])
        raw=dict(speech_claims=[dict(action_type='add',ingredient='salt',time=5.81,id=2,kind='explicit')])
        result=merge(recipe,raw,[(*match,T[0],T)])
        self.assertEqual(result['ingredients'],recipe['ingredients'])
        g=result['steps'][0]['gesture_review']
        self.assertEqual(g['time'],6.298);self.assertEqual(g['target'],'mixing_bowl')
        print('Reconstructed replay:',g['portion'],g['time'],g['basis'])
    def test_missing(self):self.assertIsNone(unify([A,B],[C,row(pickup=None)],T))
    def test_late(self):self.assertIsNone(unify([A,B],[C,row(over_target=7,after=8)],T))
    def test_conflict(self):self.assertIsNone(unify([A,B],[C,row(target='pan')],T))
    def test_no_context(self):self.assertIsNone(unify([A,C],[C,D],T))
    def test_conflicting_tool(self):self.assertIsNone(unify([row(tool='spoon',action='pour',change='stream',portion='unknown'),B],[C,D],T))
    def test_no_motion(self):self.assertIsNone(region(np.zeros((8,120,240,3),np.uint8)))
    def test_crop(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);frames=[]
            for i,t in enumerate(T):
                a=np.zeros((360,640,3),np.uint8);a[170:220,250+i*15:275+i*15]=240
                p=root/f'f{i}.jpg';encode(a,p);frames.append(v.Frame(i,t,p))
            group,box=crops(frames,root)
            self.assertEqual([f.time for f in group],T)
if __name__=='__main__':unittest.main()

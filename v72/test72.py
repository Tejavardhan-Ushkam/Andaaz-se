from test71 import p
from types import SimpleNamespace
import unittest,asr72,wording72
class Cases(unittest.TestCase):
 def setUp(self):
    self.frames=[p.v.Frame(i,i,None) for i in range(30)]
 def captions(self,n,fail=False):
    class R:
        metrics=[]
        def run(self,jobs):
            return [{} if prompt==p.ALT and fail else {'frames':[{'t':f.time,'caption':'Chopping carrots in position '+str(f.id//3)} for f in group]} for _,_,group,prompt in jobs]
    return p.caption_stream(R(),self.frames,n)
 def test_all_sizes(self):
    for n in (4,8,12):
        rows=self.captions(n)
        self.assertEqual(len(rows),30);self.assertEqual(len(p.distinct(rows)),10)
 def test_lost_retry(self):self.assertEqual(len(self.captions(8,True)),30)
 def test_leak(self):
    a,m=p.batch_caps({'frames':[{'t':0,'caption':'visible hand action, tool and food state'}]},self.frames)
    self.assertFalse(a);self.assertEqual(m['placeholders'],1)
 def test_auto(self):
    import numpy as np
    it=iter(['en','hi','hi'])
    m=SimpleNamespace(transcribe=lambda *a,**kw:(None,SimpleNamespace(duration_after_vad=8,language_probability=.87,language=next(it))))
    self.assertEqual(asr72.vote(np.zeros(40*16000),m),'hi')
 def test_drift(self):
    self.assertFalse(wording72.guard(dict(instruction='Cut some vegetables.',audio_evidence=[dict(text='We are ready to go slowly and start cutting them out.')])))
    self.assertTrue(wording72.guard(dict(instruction='Chop the vegetables.',audio_evidence=[dict(text='Chop the vegetables now.')])))
 def test_clean(self):
    self.assertFalse(wording72.guard(dict(instruction='Clean our hands.')))
    self.assertTrue(wording72.guard(dict(instruction='Clean the mushrooms.')))
 def test_cue(self):
    e=dict(valid=True,kind='pour',target='pan',direction='into',observation='Pour from a bowl into the pan.',interval=dict(start=1,end=3))
    link=dict(status='probable',event=e,margin=.5,lag=1,direction='into')
    s=dict(transfer_evidence=[link]);wording72.annotate(dict(steps=[s]));self.assertIn('bowl',s['visual_cue'])
    e['conflict']=True;s=dict(transfer_evidence=[link]);wording72.annotate(dict(steps=[s]));self.assertNotIn('visual_cue',s)
if __name__=='__main__':unittest.main()

from test50 import tr
import unittest,engine70,perception71 as p,editor71
class Release(unittest.TestCase):
 def setUp(self):self.fs=[p.v.Frame(i,i,None) for i in range(6)]
 def test_median(self):self.assertEqual(p.near([1,3,None,float('nan')],self.fs).time,2)
 def test_blank(self):self.assertIsNone(p.near([None],self.fs))
 def test_array(self):self.assertIn('frames',engine70.read('[]'))
 def test_no_doneness(self):
    for cue in ('The food is golden and done.', 'The sauce becomes thick and ready.'):
        self.assertFalse(editor71.promote({'instruction':'Stir until thick.'},dict(cue=cue,same_food=True,before=[1],after=[4]),self.fs))
 def test_wrong_target(self):
    self.assertFalse(p.verdict(dict(target='unknown',direction='into',answer='yes',kind='pour',signal='stream',observation='Visible stream of liquid',seconds=[2]),self.fs)['valid'])
if __name__=='__main__':unittest.main()

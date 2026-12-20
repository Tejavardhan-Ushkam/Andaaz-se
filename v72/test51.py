from test50 import tr,step,build,F,t,m
import unittest
class Regression(unittest.TestCase):
    def test_recap(self):
        data=tr("cumin and turmeric if you'd like of course you can use your favorite curry","powder we're going to add some salt at this stage")
        rows=[step('add','add salt',[1],[1,2],measure=1,foods=['salt'])]
        for i in range(3,18,2):
            rows.append(step('add','add '+('more ' if i>3 else '')+'curry powder to meat',[1],[i,i+1],foods=['curry powder'],cue='yellow and red powder'))
        r=build(data,*rows)
        self.assertEqual([s['instruction'] for s in r['steps']],['Add the spice mixture.','Add a little salt.'])
        self.assertEqual({i['name']:i['amount'] for i in r['ingredients']},{'salt':'a little','cumin':None,'turmeric':None})
        self.assertEqual(r['steps'][1]['visual_frames'],[])
    def test_shared_time(self):
        data=tr("take two tablespoons of chili powder","put in one tablespoon of cumin. That's","two tablespoons of chili powder, one tablespoon of cumin.","this in. We're gonna let this cook about an additional three minutes.")
        rows=[step('add','',[1],measure=1),step('add','',[2],measure=2),step('mix','stir all ingredients together',[4],[12,13],foods=['salt','mustard'],cue='wooden spoon')]
        r=t.build(dict(steps=rows,questions=['What is in frame 9?']),data,F,*m.ledger(data))[0]
        self.assertEqual([i['name'] for i in r['ingredients']],['chili powder','cumin'])
        self.assertIn('three minutes',r['steps'][-1]['instruction'])
        self.assertFalse(r['questions'])
    def test_ambiguous(self):
        r=build(tr('Stir.'),step('pour','pour water into the pan',[],[2,3],foods=['water'],cue='white liquid'))
        self.assertEqual(r['steps'][0]['instruction'],'Pour the liquid into the pan.')
        self.assertFalse(r['ingredients'])
    def test_known_liquid(self):
        r=build(tr('pour in the milk'),step('pour','pour milk into the pan',[1],[2,3],foods=['milk'],cue='white liquid'))
        self.assertIn('milk',r['steps'][0]['instruction'])
    def test_named_method(self):
        r=build(tr('use a meat tenderizer'),step('pound','use a meat tenderizer on the chicken',[1],[3,4],foods=['chicken'],cue='tenderizer on chicken'))
        self.assertIn('chicken',r['steps'][0]['instruction'])
        self.assertIsNone(r['steps'][0]['visual_cue'])
    def test_real_repeat(self):
        r=build(tr('add oil','add more oil'),step('add','add oil',[1],[1,2],foods=['oil']),step('add','add more oil',[2],[3,4],foods=['oil']))
        self.assertEqual(len(r['steps']),2)
    def test_no_orphan_negation(self):
        r=build(tr('do not add a little salt'),step('stir','Stir.',[],[1,2]))
        self.assertFalse(r['ingredients'])
if __name__=='__main__':unittest.main()

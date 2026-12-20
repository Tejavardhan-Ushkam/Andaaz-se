from test50 import tr,build,step
import unittest,roles
class Test(unittest.TestCase):
    def test_tools(self):
        for n in ('pan','a mixing bowl','gas stove','spatula','तवा','గిన్నె'):
            self.assertEqual(roles.classify(n,[]),'equipment')
    def test_not_tools(self):
        for n in ('pancetta','bread','pan juices','egg','egg whites','bell pepper','chickpeas'):
            self.assertEqual(roles.classify(n,[]),'food')
    def test_waste(self):
        self.assertEqual(roles.classify('onion peels',['Throwing the onion peels in the dustbin.']),'discarded')
        self.assertEqual(roles.classify('eggshell',[]),'waste')
    def test_reuse(self):
        self.assertEqual(roles.classify('lemon peel',['Add lemon peel.','Discard lemon peel.']),'food')
    def test_mixed(self):
        d=tr('Discard the peel and chop the onion.')
        r=roles.apply(build(d,step('cut',d['segments'][0]['text'],[1])),d)
        self.assertIn('chop',r['steps'][0]['instruction'])
    def test_remove(self):
        d=tr('Remove eggshell fragments from the bowl.')
        r=roles.apply(build(d,step('remove',d['segments'][0]['text'],[1],foods=['bowl','eggshell'])),d)
        self.assertTrue(r['steps']);self.assertFalse(r['ingredients'])
    def test_recover(self):
        d=tr('Crack the egg.','Throw the eggshell in the dustbin.','cutting the green chili now,','putting the green chilies in the bowl,')
        r=roles.apply(build(d,step('crack','Crack the egg.',[1],foods=['egg']),step('discard',d['segments'][1]['text'],[2],foods=['eggshell'])),d)
        self.assertEqual([x['name'] for x in r['ingredients']],['egg','green chili'])
        self.assertEqual(len(r['steps']),3)
    def test_optional(self):
        d=tr('Whisk.','If you like, add green chili.')
        self.assertFalse(roles.apply(build(d,step('mix','Whisk.',[1])),d)['ingredients'])
    def test_pour(self):
        d=tr('pouring the egg mixture in the pan')
        s=dict(start=0,instruction='Pour the egg mixture into the pan.')
        self.assertEqual(roles.anchors([s],d)[0]['start'],1.7)
        self.assertEqual(s['start'],0)
    def test_distinct(self):
        d=tr('pouring the milk in the pan')
        s=dict(start=0,instruction='Pour oil into the pan.')
        self.assertEqual(roles.anchors([s],d)[0]['start'],0)
    def test_seasoning(self):
        d=tr('Mix the eggs.')
        d['language']='en'
        r=roles.apply(build(d,step('mix','Mix eggs, salt and pepper in a bowl.',[1],foods=['eggs','salt','pepper'])),d)
        self.assertEqual(r['steps'][0]['instruction'],'Mix eggs and seasoning in a bowl.')
        self.assertEqual([x['name'] for x in r['ingredients']],['eggs'])
    def test_boundary(self):
        d=tr('Mix.','need to provide salt and salt in the bowl')
        r=roles.apply(build(d,step('mix','Mix.',[1])),d)
        self.assertEqual(r['ingredients'][0]['name'],'salt')
        self.assertIsNone(r['ingredients'][0]['amount'])
    def test_split_oil(self):
        d=tr('turning the stove on putting','oil in the pan')
        d['segments'][0]['end_seconds']=5
        s=dict(start=13,instruction='Pour oil into the pan.')
        self.assertEqual(roles.anchors([s],d)[0]['start'],6.7)
if __name__=='__main__':unittest.main()

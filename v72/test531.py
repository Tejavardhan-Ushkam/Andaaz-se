from test50 import tr,step,build
import unittest
class Scope(unittest.TestCase):
    def check(self,a,b,expected):
        d=tr(a,b)
        d['segments'][0]['end_seconds']=5
        r=build(d,step('mix','Stir.',[],[1,2]))
        self.assertEqual([x['instruction'] for x in r['steps'] if x['action_type']=='add'],expected)
    def test_join(self):
        self.check("cumin and turmeric if you'd like of course you can use your favorite curry","powder we're going to add some salt at this stage",['Add a little salt.'])
    def test_other(self):
        self.check("If you like you can use almond milk","we are going to pour a little water",['Add a little water.'])
    def test_condition(self):
        self.check('If it tastes bland','add a little salt',[])
    def test_negative(self):
        self.check('Do not','add a little salt',[])
    def test_optional(self):
        self.check('If you like you can use coconut milk','or add a little water',[])
if __name__=='__main__':unittest.main()

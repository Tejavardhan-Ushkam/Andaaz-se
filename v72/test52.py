from test50 import tr,step,build,F,t,m
import unittest
class Regression(unittest.TestCase):
    def test_spice_views(self):
        d=tr("cumin and turmeric if you'd like use your favorite curry","powder we're going to add some salt")
        def generic(i):
            return step('add','Add curry powder.',[1],[i,i+1],foods=['curry powder'])
        r=build(d,generic(1),step('add','Add cumin and turmeric to meat.',[1],[4,5],foods=['cumin','turmeric']),generic(5),generic(7))
        self.assertEqual([s['instruction'] for s in r['steps']],['Add cumin and turmeric to meat.','Add a little salt.'])
    def test_competition(self):
        d=tr('take two tablespoons of chili powder','put in one tablespoon of cumin')
        rows=[step('add','Add red pepper to meat.',[],[3,4],foods=['red pepper','meat']),step('add','Add mustard to meat.',[],[12,13],foods=['mustard']),step('mix','Stir meat.',[],[15,16])]
        r=t.build(dict(steps=rows,questions=['What was the yellow liquid added?']),d,F,*m.ledger(d))[0]
        self.assertEqual([s['instruction'] for s in r['steps']],['Add 2 tablespoons of chili powder.','Add 1 tablespoon of cumin.','Stir meat.'])
        self.assertFalse(r['questions'])
    def test_distinct(self):
        r=build(tr('add two tablespoons of sugar and add berries'),step('add','Add berries.',[1],[3,4],foods=['berries']))
        self.assertTrue(any('berries' in s['instruction'] for s in r['steps']))
    def test_far(self):
        r=build(tr('add two tablespoons of sugar'),step('add','Add berries.',[],[15,16],foods=['berries']))
        self.assertTrue(any('berries' in s['instruction'] for s in r['steps']))
    def test_liquid(self):
        r=build(tr('Stir.'),step('pour','pour water into pan',[],[2,3],foods=['water'],cue='white liquid'))
        self.assertEqual(r['steps'][0]['instruction'],'Pour the liquid into the pan.')
        self.assertNotIn('water',str(r['steps'][0]['visual_frames']))
    def test_empty_audio(self):
        d=tr('No narration');d['segments']=[]
        self.assertEqual(len(build(d,step('fold','Fold gently.',[],[1,2]))['steps']),1)
    def test_file_replay(self):
        import tempfile,json,uuid,hashlib,subprocess,contextlib,io
        from pathlib import Path
        from unittest.mock import patch
        import replay52 as runner
        class Stub:
            def converse(self,**kw):
                data=dict(steps=[step('add','Add salt.',[1],[1,2],measure=1)])
                if kw['messages'][0]['content'][0]['text']==runner.engine53.PROMPT:
                    data=dict(tool='fingers',action='pinch',target='pan',pickup=1,over_target=4,after=6,portion='pinch',change='finger_opening')
                return dict(stopReason='end_turn',output=dict(message=dict(content=[dict(text=json.dumps(data))])),usage={})
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            video=root/'clip.mp4'
            subprocess.run(['ffmpeg','-v','error','-f','lavfi','-i','testsrc2=size=320x180:rate=25','-t','12','-threads','1',str(video)],check=True)
            job=str(uuid.uuid4())
            data=tr('Add a little salt')
            cache={}
            runner.engine53.generate_recipe(data,video,lambda x:None,client=Stub(),cache=cache)
            def put(path,obj):
                file=root/path
                file.parent.mkdir(parents=True,exist_ok=True)
                file.write_text(json.dumps(obj))
            put('eval42-panel1/panel.json',{c:dict(file=str(video),sha256=hashlib.sha256(video.read_bytes()).hexdigest()) for c in 'ABCD'})
            put('eval42-panel1/report.json',{c:dict(job=job) for c in 'ABCD'})
            put('studio/artifacts/jobs/'+job+'/transcript.json',data)
            put('eval51-panel1/'+job+'/cache.json',cache)
            output=io.StringIO()
            with patch.object(runner,'ROOT',root),contextlib.redirect_stdout(output):
                runner.run()
            self.assertEqual(output.getvalue().count('REUSED 3 UNAVAILABLE []'),4)
            self.assertIn('Add a pinch of salt.',output.getvalue())
if __name__=='__main__':unittest.main()

import unittest
from pathlib import Path
from v2_engine import literal_quantity_claims, merge_literal_claims, build_recipe, align_gesture, Frame

def transcript(text):
    words=text.split()
    return {"language":"en","duration":12,"source":"s3://test/fixture.mp4","segments":[
        {"text":text,"start_seconds":0,"end_seconds":len(words)*.38,
         "avg_logprob":-.04,"no_speech_prob":0,"compression_ratio":2.1,
         "words":[{"word":w,"start":i*.38,"end":(i+1)*.38,"probability":.96} for i,w in enumerate(words)]}]}

def gesture(kind,start,end):
    return {"kind":kind,"ingredient":"","start":start,"end":end,
            "observation":"Observed transfer","frames":[Frame(1001,start,Path("x")),Frame(1002,end,Path("x"))]}

class TestsV25(unittest.TestCase):
    def test_actual_asr_text_two_claims(self):
        tr=transcript("salt about one teaspoonful add a little bit of chili powder depends if you want it very spicy you can go for more")
        c=literal_quantity_claims(tr)
        self.assertEqual([(x["ingredient"],x["kind"],x["quote"]) for x in c],
                         [("salt","explicit","about one teaspoonful"),("chili","vague","a little bit of")])
        self.assertNotEqual(c[0]["claim_key"],c[1]["claim_key"])
        self.assertLess(c[0]["time"],c[1]["time"])
        self.assertEqual(merge_literal_claims(tr,[{"id":1,"ingredient":"salt","action_type":"add","time":5}]),c)
        self.assertEqual(align_gesture(gesture("pour",0,1),c)["ingredient"],"salt")
        r=build_recipe("",c,[],[gesture("pour",0,1)],tr)
        self.assertIn("spoken amount",r["steps"][0]["instruction"])
        self.assertEqual(r["steps"][0]["gesture"]["spoken_quantity"],"about one teaspoonful")
        self.assertIsNone(r["steps"][0]["gesture"]["quantity_estimate"])
        self.assertEqual(r["ingredients"][0]["quantity_source"],"speech")
        self.assertTrue(any(s["time_source"]=="transcript" and "chili" in s["instruction"] for s in r["steps"]))
    def test_hindi_vague_and_confidence(self):
        tr=transcript("बीच में थोड़ा पानी डालेंगे")
        c=literal_quantity_claims(tr)
        self.assertEqual([(x["ingredient"],x["kind"]) for x in c],[("water","vague")])
        tr["segments"][0]["words"][2]["probability"]=.2
        self.assertEqual(literal_quantity_claims(tr),[])
    def test_no_negated_or_unrelated(self):
        for text in ("do not add a little salt","a little salt is on the shelf","थोड़ी सी आज कम करेंगे"):
            self.assertEqual(literal_quantity_claims(transcript(text)),[])
    def test_vague_estimate_only_with_supported_kind(self):
        tr=transcript("add a little turmeric")
        c=literal_quantity_claims(tr)
        self.assertEqual(c[0]["ingredient"],"turmeric")
        r=build_recipe("",c,[],[gesture("half_spoon",.5,1)],tr)
        self.assertIn("half of the spoon shown",r["steps"][0]["gesture"]["quantity_estimate"])
        self.assertNotIn("teaspoon",r["steps"][0]["instruction"])

if __name__=="__main__": unittest.main()

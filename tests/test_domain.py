import unittest,sys,math
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from civic.domain import *

class Domain(unittest.TestCase):
    def test_map_coordinates(self):
        point={"lat":13.082714,"lng":80.270719}
        self.assertEqual(map_pin(point),{"lat":13.08271,"lng":80.27072})
        self.assertEqual(map_pin(point,public=True),{"lat":13.08,"lng":80.27})
        self.assertIsNone(map_pin(None))
        for invalid in [{},[],{"lat":0},dict(point,lat=True),dict(point,lng=181),
                        dict(point,lat=90),dict(point,lng=math.nan),dict(point,extra=1)]:
            with self.assertRaises(ValueError):
                map_pin(invalid)

    def test_saved_route(self):
        steps=dict(language=dict(ok=True,value=dict(source="eng_Latn")),
                   classification=dict(ok=True,value=[dict(name="Water Supply",score=.91)]))
        self.assertEqual(saved_route(steps,.75),"Water Supply")
        self.assertIsNone(saved_route(steps,.95))
        steps["language"]["value"]["source"]="mixed"
        self.assertIsNone(saved_route(steps,.75))
        self.assertIsNone(saved_route({},.75))
        self.assertIsNone(saved_route(None,.75))

    def test_automatic_routing(self):
        steps=dict(language=dict(ok=True,value=dict(source="eng_Latn")),
                   classification=dict(ok=True,value=[dict(name="Water Supply",score=.91)]))
        active={"Water Supply":1,"Electricity":2}
        self.assertEqual(routing_decision(steps,.75,active,"MEDIUM",None),1)
        self.assertEqual(routing_decision(steps,.75,active,"CRITICAL",1),1)
        self.assertIsNone(routing_decision(steps,.75,active,"CRITICAL",2))
        self.assertIsNone(routing_decision(steps,.75,{},"LOW",None))
        self.assertIsNone(routing_decision(steps,.95,active,"LOW",1))
        steps["classification"]["value"]=[dict(name="Water Supply",score=.52),dict(name="Electricity",score=.48)]
        self.assertIsNone(routing_decision(steps,.5,active,"LOW",1))

    def test_urgency(self):
        for text,result in [("urgent immediately!!","UNKNOWN"),("minor litter","LOW"),("No exposed live wires","UNKNOWN"),
                            ("repeated water outage","MEDIUM"),("outage for 5 days","HIGH"),("exposed live wires","CRITICAL"),
                            ("hundreds of families","HIGH"),("minor inconvenience but sparking","HIGH"),("","UNKNOWN")]:
            with self.subTest(text=text):
                self.assertEqual(assess(text)["level"],result)
                self.assertTrue(assess(text)["review"])

    def test_languages(self):
        for text,lang in [("தண்ணீர்","tam_Taml"),("पानी","hin_Deva"),("నీరు","tel_Telu"),("Hello","eng_Latn"),
                          ("hello தமிழ்","mixed or unsupported"),("水","mixed or unsupported"),("","mixed or unsupported")]:
            self.assertEqual(language(text),lang)

    def test_route(self):
        def route(*v):
            return choose([dict(name=str(i),score=x) for i,x in enumerate(v)],.7)
        self.assertIsNone(route(.5,.49))
        self.assertIsNone(route(float("nan")))
        self.assertIsNone(route(1.5))
        self.assertIsNone(route())
        self.assertEqual(route(.82,.18),"0")

    def test_matching(self):
        self.assertAlmostEqual(cosine([1,1],[2,2]),1)
        self.assertEqual(cosine([1,0],[0,1]),0)
        self.assertRaises(ValueError,cosine,[1],[0,1])
        self.assertRaises(ValueError,cosine,[math.nan],[1])

    def test_contact(self):
        for text in ["hello@example.test","call 98765 43210","https://example.test","My address is here"]:
            self.assertRegex(text,CONTACT)
        self.assertNotRegex("Pothole near Ward 8",CONTACT)

    def test_lifecycle(self):
        self.assertNotIn("RESOLVED",NEXT["DRAFT"])
        self.assertNotIn("CLOSED",NEXT["IN_PROGRESS"])
        self.assertFalse(NEXT.get("CLOSED"))
        self.assertIn("ASSIGNED",NEXT["UNDER_REVIEW"])
        self.assertIn("IN_PROGRESS",NEXT["AWAITING_INFORMATION"])

    def test_unavailable_integrations(self):
        from unittest.mock import patch
        import os
        from civic import adapters
        with patch.dict(os.environ,{"ALLOW_EXTERNAL_AI":"0","E5_PATH":""}):
            self.assertRaises(RuntimeError,adapters.summarize,"Private description")
            self.assertRaises(RuntimeError,adapters.configured,"E5_PATH")
            self.assertRaises(ValueError,adapters.normalize,"mixed தமிழ்")
            self.assertEqual(adapters.normalize("Citizen report")["source"],"eng_Latn")

    def test_classifier_contract(self):
        from unittest.mock import patch
        from civic import adapters
        text="A petition with sufficient words"
        with patch("civic.adapters.classifier") as model:
            model.return_value.return_value=[dict(label="Unapproved",score=1)]
            self.assertRaises(ValueError,adapters.classify,text)
            model.return_value.return_value=[dict(label=d,score=.8) for d in DEPARTMENTS]
            self.assertRaises(ValueError,adapters.classify,text)
            self.assertRaises(ValueError,adapters.classify,"short")
            self.assertRaises(ValueError,cosine,[0,0],[1,0])

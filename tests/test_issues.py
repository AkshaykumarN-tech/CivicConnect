import sys
from pathlib import Path
import unittest

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from civic.issues import issue_parts, issue_scores, qualified

class IssueRouting(unittest.TestCase):
    sample="Drainage leakage and due to that road got damaged"

    def test_two_independent_scores(self):
        def classify(part):
            return [{"name":"Sanitation and Waste Management" if "Drainage" in part else "Roads and Infrastructure","score":.91}]
        scores=issue_scores(self.sample,classify)
        self.assertEqual(len(scores),2)
        self.assertEqual(len(qualified(scores,.75)),2)
        scores[1]["predictions"][0]["score"]=.74
        self.assertEqual(list(qualified(scores,.4)),["Sanitation and Waste Management"])
        self.assertFalse(qualified(scores,.92))

    def test_three_and_repetition(self):
        parts=issue_parts(self.sample+". Power outage. Power outage.")
        self.assertEqual(len(parts),3)
        self.assertEqual(len(issue_parts("Drainage leakage damaged the road")),2)

    def test_no_additional_access_for_mentions(self):
        for suffix in ("near the main road","and the road is not damaged","and road damage was fixed",
                       "and road damage could occur","and no road damage","and School Road"):
            self.assertFalse(issue_parts("Drainage leakage "+suffix),suffix)

    def test_wrong_winner(self):
        scores=issue_scores(self.sample,lambda _: [dict(name="Electricity",score=.99)])
        self.assertEqual(qualified(scores,.75),{})

    def test_road_damage_with_cause(self):
        for text in ("Road damage due to drainage", "Road damaged because of drainage leakage",
                     "Due to drainage overflow, the road has been damaged",
                     "Sewage overflow caused damage to the road"):
            parts=issue_parts(text)
            self.assertEqual(parts.get("Roads and Infrastructure"),"road got damaged",text)
            self.assertIn("Sanitation and Waste Management",parts)
        scores=issue_scores("Road damage due to drainage",
                            lambda _: [dict(name="Roads and Infrastructure",score=.82)])
        self.assertEqual(qualified(scores,.75),{"Roads and Infrastructure":.82})
        self.assertEqual(qualified(scores,.85),{})
        for text in ("No road damage due to drainage", "Road damage due to drainage already repaired",
                     "Drainage overflow near Main Road", "Drainage might cause road damage"):
            self.assertFalse(issue_parts(text),text)

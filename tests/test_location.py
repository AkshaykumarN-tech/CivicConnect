import sys
import unittest
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from civic.location_v1 import same_location


class DuplicateLocations(unittest.TestCase):
    origin = dict(lat=13.0, lng=80.0)

    def test_areas(self):
        self.assertTrue(same_location("  Cedar  ward",None,"CEDAR WARD",None))
        self.assertTrue(same_location("Cedar Ward",self.origin,"cedar ward",None))
        self.assertFalse(same_location("Ward 1",None,"Ward 11",None))
        self.assertFalse(same_location("Cedar",self.origin,"Oak",self.origin))

    def test_require_comparable_evidence(self):
        self.assertFalse(same_location("",None,"",None))
        self.assertFalse(same_location("Cedar",None,"",self.origin))
        self.assertFalse(same_location("",self.origin,"",None))

    def test_raw_pins_override_broad_area(self):
        near=dict(lat=13.00089,lng=80.0)
        far=dict(lat=13.00091,lng=80.0)
        self.assertTrue(same_location("",self.origin,"",near))
        self.assertFalse(same_location("Cedar",self.origin,"Cedar",far))
        self.assertFalse(same_location("Cedar",self.origin,"Cedar",{}))

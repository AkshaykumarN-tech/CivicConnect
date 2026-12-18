import sys
import unittest
from datetime import datetime, timezone, timedelta
from pathlib import Path

sys.path.insert(0,str(Path(__file__).resolve().parents[1]/"backend"))
from civic.performance import performance


class PerformanceTests(unittest.TestCase):
    now=datetime(2026,1,4,18,30,tzinfo=timezone.utc)  # Monday midnight in India

    def report(self,*rows):
        defaults=dict(department__name="Water",submitted=self.now-timedelta(days=7),
                      status="ASSIGNED",first_resolution=None,rating=None,has_feedback=False)
        return performance([{**defaults,**r} for r in rows],self.now,7)

    def test_boundaries(self):
        report=self.report({},dict(submitted=self.now-timedelta(days=7)+timedelta(seconds=1)),
                           dict(status="REJECTED"),dict(department__name=None,submitted=self.now))
        self.assertEqual(report["overall"]["overdue"],1)
        self.assertEqual(report["overall"]["open"],3)
        self.assertEqual(report["departments"][1]["name"],"Unassigned")
        series=report["trends"]
        self.assertEqual(series["weekly"][-1]["start"],"2026-01-05")
        self.assertEqual(series["weekly"][-1]["submitted"],1)
        self.assertEqual(series["daily"][-1]["submitted"],1)
        self.assertEqual(series["monthly"][-2]["submitted"],3)

    def test_closed_and_legacy(self):
        report=self.report(dict(status="CLOSED",first_resolution=self.now,rating=4,has_feedback=True),
                           dict(status="RESOLVED",has_feedback=True))
        total=report["overall"]
        self.assertEqual(total["satisfaction"],4)
        self.assertEqual(total["feedback"],2)
        self.assertEqual(total["timed"],1)
        self.assertEqual(total["mean_hours"],168)
        self.assertEqual(report["trends"]["monthly"][-1]["resolved"],1)
        self.assertEqual(total["overdue"],0)

    def test_empty(self):
        report=self.report()
        self.assertIsNone(report["overall"]["satisfaction"])
        self.assertIsNone(report["overall"]["mean_hours"])
        self.assertEqual(len(report["trends"]["daily"]),14)
        self.assertEqual(report["departments"],[])

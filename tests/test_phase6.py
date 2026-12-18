import sys
import unittest
from pathlib import Path
from unittest.mock import patch

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root))
sys.path.insert(0,str(root/"backend"))
from ml.phase6 import cases, evaluate_models
from civic.domain import assess
from civic.adapters import normalize


class PhaseSix(unittest.TestCase):
    def test_explicit_risk(self):
        for text in ["A wall has collapsed near the garden", "Visitors are struggling to breathe.",
                     "An armed individual is attacking pedestrians", "Poisonous gas at the dump"]:
            self.assertEqual(assess(text)["level"],"CRITICAL",text)
        for text in ["There is no evidence of toxic gas", "No live wires were found",
                     "The roof is not collapsing", "The exposed wires were repaired",
                     "Extremely urgent! Please help immediately."]:
            self.assertEqual(assess(text)["level"],"UNKNOWN",text)
        self.assertEqual(assess("No toxic gas. The building collapsed.")["level"],"CRITICAL")

    def test_translated_hazards(self):
        for text in ("The footbridge is collapsing.", "An armed person attacks travellers.",
                     "An electric wire is lying in water.", "The tower is going to fall onto vehicles."):
            self.assertEqual(assess(text)["level"],"CRITICAL",text)
        for text in ("The bridge is not collapsing.", "A power line is not in the water.",
                     "Footbridge collapse drill", "No armed person attacks travellers.",
                     "An electric wire hangs above the water."):
            self.assertNotEqual(assess(text)["level"],"CRITICAL",text)
        self.assertEqual(assess("Waste has not been collected.")["level"],"MEDIUM")
        self.assertEqual(assess("Sewage water is overflowing.")["level"],"HIGH")

    def test_duration(self):
        self.assertEqual(assess("No drinking water for three days")["level"],"HIGH")
        self.assertEqual(assess("No water for one week")["level"],"HIGH")
        self.assertEqual(assess("Power cuts daily")["level"],"MEDIUM")

    def test_separate_clauses(self):
        with patch('civic.adapters.translate',return_value='Water is leaking.') as translate:
            result=normalize('Check pipe; నీరు కారుతోంది.')
            self.assertEqual(result['source'],'mixed')
            self.assertEqual(result['text'],'Check pipe Water is leaking.')
            with self.assertRaises(ValueError):
                normalize('Water నీరు కారుతోంది.')
            translate.assert_called_once()

    def test_scorecard_includes_failures(self):
        samples=list(cases())
        self.assertEqual(len(samples),96)
        def unavailable(text):
            raise RuntimeError()
        result=evaluate_models(samples,unavailable,unavailable)
        self.assertEqual(len(result['mixed']),36)
        self.assertFalse(any(c['passed'] for c in result['mixed']))
        for stats in result['metrics'].values():
            self.assertEqual(stats['total'],24)
            self.assertEqual(stats['failures'],24)
            self.assertEqual(stats['routed'],0)

    def test_mixed_review_policy(self):
        with patch('civic.adapters.translate',return_value='A synthetic translated text.'):
            result=evaluate_models(list(cases()),normalize,lambda t:[{'name':'Electricity','score':.3}])
        self.assertTrue(all(c['passed'] for c in result['mixed']))
        self.assertEqual(sum(s['routed'] for s in result['metrics'].values()),0)

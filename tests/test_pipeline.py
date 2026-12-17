import os
import sys
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))
from civic.readiness import integrations, stage_metrics
from civic.adapters import summarize
from ml.validate import check_pairs


class PipelineTests(unittest.TestCase):
    def test_external_processing_requires_explicit_opt_in(self):
        http = Mock()
        with patch.dict(sys.modules, requests=http), patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                summarize("private")
            http.post.assert_not_called()

    def test_summary_contract(self):
        import json
        http = Mock()
        settings = dict(ALLOW_EXTERNAL_AI="1", GEMINI_MODEL="test-model", GEMINI_API_KEY="secret-token")
        fields = dict(summary="Example", location="", issue="Example", action="", evidence="")
        with patch.dict(sys.modules, requests=http), patch.dict(os.environ, settings):
            for payload in [fields, {}, dict(fields, summary=" "), dict(fields, issue=42)]:
                http.post.return_value.json.return_value = {
                    "candidates": [{"content": {"parts": [{"text": json.dumps(payload)}]}}]
                }
                if payload == fields:
                    self.assertEqual(summarize("Example"), fields)
                    self.assertNotIn("secret-token", http.post.call_args.args[0])
                    self.assertIn("timeout", http.post.call_args.kwargs)
                else:
                    with self.assertRaises(ValueError):
                        summarize("Example")
            http.post.side_effect = TimeoutError
            with self.assertRaises(TimeoutError):
                summarize("Example")

    def test_no_credentials_in_diagnostics(self):
        env = dict(GEMINI_API_KEY="key-value", CLOUDINARY_URL="private-credential",
                   GEMINI_MODEL="configured", ALLOW_EXTERNAL_AI="1")
        with patch.dict(os.environ, env, clear=True):
            report = integrations()
            self.assertNotIn("key-value", str(report))
            self.assertNotIn("private-credential", str(report))
            self.assertIn("connection unverified", str(report))
            self.assertIn("External processing disabled", str(integrations(False)))

    def test_stage_metrics(self):
        self.assertEqual(stage_metrics([]), [])
        jobs = [
            {"classification": {"ok": True, "ms": 14, "value": "private"},
             "routing": {"ok": True}},
            {"classification": {"ok": False, "ms": 8}},
        ]
        self.assertEqual(stage_metrics(jobs), [
            dict(name="classification", total=2, success=1, ms=11.0)
        ])

    def test_duplicate_pair_integrity(self):
        records = {"a": dict(group=1, split="test"), "b": dict(group=1, split="test"),
                   "c": dict(group=2, split="train")}
        pair = dict(left="a", right="b", split="test", duplicate="1")
        self.assertEqual(check_pairs(records, [pair])["test", 1], 1)
        for bad in [dict(pair, right="a"), dict(pair, duplicate="0"),
                    dict(pair, right="c", duplicate="0"), dict(pair, split="train")]:
            with self.assertRaises(ValueError):
                check_pairs(records, [bad])
        with self.assertRaises(ValueError):
            check_pairs(records, [pair, dict(pair, left="b", right="a")])

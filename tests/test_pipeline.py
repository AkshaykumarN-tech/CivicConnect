import os
import sys
import unittest
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

root = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(root / "backend"))
sys.path.insert(0, str(root))
from civic.readiness import integrations, stage_metrics
from civic.adapters import summarize
from civic import gemini
from ml.validate import check_pairs


class PipelineTests(unittest.TestCase):
    def test_gemini_activation_and_removal(self):
        with tempfile.TemporaryDirectory() as folder, \
             patch.dict(os.environ, {"CIVIC_GEMINI_DIR":folder,"ALLOW_PRIVATE_AI":"1"}), \
             patch.object(sys, "argv", ["gemini"]), patch.object(sys.stdin,"isatty",return_value=True), \
             patch("builtins.input",side_effect=["","","","ENABLE"]), patch("builtins.print") as output, \
             patch("getpass.getpass",return_value="fixture-key"), patch.object(gemini,"request_summary",return_value={}):
            gemini.configure()
            self.assertFalse((Path(folder)/"settings.json").exists())
            gemini.configure()
            self.assertEqual(gemini.settings(),(True,gemini.DEFAULT_MODEL,"fixture-key",False))
            sys.argv.append("--disable")
            gemini.configure()
            self.assertEqual(gemini.settings(),(False,"","",False))
            self.assertNotIn("fixture-key",str(output.mock_calls))

    def test_external_processing_requires_explicit_opt_in(self):
        http = Mock()
        with patch.dict(sys.modules, requests=http), patch.dict(os.environ, {}, clear=True):
            with self.assertRaises(RuntimeError):
                summarize("private")
            http.post.assert_not_called()

    def test_summary_contract(self):
        import json
        http = Mock()
        http.post.return_value.status_code=200
        http.exceptions.Timeout=TimeoutError
        http.exceptions.RequestException=OSError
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
                    self.assertFalse(http.post.call_args.kwargs["allow_redirects"])
                    schema=http.post.call_args.kwargs["json"]["generationConfig"]["responseJsonSchema"]
                    self.assertEqual(set(schema["required"]), set(fields))
                else:
                    with self.assertRaises(gemini.ServiceError):
                        summarize("Example")
            http.post.side_effect = TimeoutError
            with self.assertRaises(gemini.ServiceError):
                summarize("Example")

    def test_gemini_http_errors(self):
        http=Mock()
        with patch.dict(sys.modules, requests=http):
            for code in (400,401,403,404,429,503,302):
                http.post.return_value.status_code=code
                error=gemini.Disabled if code in (400,401,403,404) else gemini.ServiceError
                with self.assertRaises(error) as raised:
                    gemini.request_summary("Test petition","test-model","test-secret")
                self.assertNotIn("test-secret",str(raised.exception))
            http.post.reset_mock()
            with self.assertRaises(gemini.Disabled):
                gemini.request_summary("Contact me at person@example.com","test-model","test-secret")
            http.post.assert_not_called()

    def test_gemini_local_permission_boundaries(self):
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, {
            "CIVIC_GEMINI_DIR":folder,"ALLOW_PRIVATE_AI":"1","ALLOW_EXTERNAL_AI":"1"
        }, clear=True):
            gemini.save(folder, {"enabled":True,"model":"test-model","key":"test-secret"})
            self.assertEqual(gemini.settings(),(True,"test-model","test-secret",False))
            self.assertNotIn("test-secret",str(integrations()))
            gemini.save(folder, {"enabled":False})
            self.assertFalse(gemini.settings()[0])
            self.assertNotIn("test-secret",(Path(folder)/"settings.json").read_text())
            (Path(folder)/"settings.json").write_text("{")
            self.assertFalse(gemini.settings()[0])

    def test_gemini_blocks_invalid_content(self):
        with self.assertRaises(gemini.Disabled):
            gemini.parse_response({"promptFeedback":{"blockReason":"SAFETY"}})
        for data in [{"candidates":[]},{"candidates":[{"finishReason":"MAX_TOKENS"}]}]:
            with self.assertRaises(ValueError):
                gemini.parse_response(data)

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

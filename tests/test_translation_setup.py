import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
sys.path.insert(0, str(ROOT))
from civic.tokenization import load_tokenizer, verify_pair
from civic.adapters import check_translation_code, StageNotice
from ml.media_setup import FILES, fetch_snapshot


class TranslationSetup(unittest.TestCase):
    def test_changed_translation_code_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "modeling_indictrans.py").write_text("raise AssertionError()")
            with self.assertRaises(StageNotice):
                check_translation_code(tmp)

    def test_snapshot_lock_and_required_files(self):
        api = Mock()
        api.model_info.return_value.sha = "a" * 40
        with tempfile.TemporaryDirectory() as tmp:
            folder = Path(tmp)
            with self.assertRaises(ValueError):
                fetch_snapshot(folder, "fixture", api, Mock())
            self.assertNotIn("fixture", (folder / "revision.json").read_text())
            def download(**kwargs):
                self.assertEqual(kwargs["revision"], "a" * 40)
                self.assertNotIn("pytorch_model.bin", kwargs["allow_patterns"])
                for filename in FILES:
                    (folder / filename).write_text("fixture")
            fetch_snapshot(folder, "fixture", api, download)
            self.assertEqual(api.model_info.call_count, 1)

    def test_tokenizer_option_is_specific(self):
        module = Mock()
        with tempfile.TemporaryDirectory() as tmp, patch.dict(sys.modules, transformers=module):
            folder = Path(tmp)
            (folder / "config.json").write_text(json.dumps({"model_type":"bert"}))
            for kind in ("WordPiece", "BPE"):
                (folder / "tokenizer.json").write_text(json.dumps({
                    "model":{"type":kind}, "pre_tokenizer":{"type":"Whitespace"}}))
                load_tokenizer(folder)
                kwargs = module.AutoTokenizer.from_pretrained.call_args.kwargs
                self.assertTrue(kwargs["local_files_only"])
                if kind == "WordPiece":
                    self.assertIs(kwargs["fix_mistral_regex"], False)
                else:
                    self.assertNotIn("fix_mistral_regex", kwargs)

    def test_tokenizer_comparison_rejects_drift(self):
        with patch("civic.tokenization.load_tokenizer") as loader:
            base = Mock(return_value={"input_ids":[1,2]})
            other = Mock(return_value={"input_ids":[1,3]})
            loader.side_effect = [base, base, base, other]
            self.assertEqual(verify_pair("a","b",["abc"]),1)
            with self.assertRaises(ValueError):
                verify_pair("a","b",["abc"])

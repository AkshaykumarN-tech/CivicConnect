import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

from ml.download import REPOS, download


class Downloads(unittest.TestCase):
    def test_revision_lock_and_file_selection(self):
        api = Mock()
        api.model_info.return_value.sha = "a"*40

        def snapshot(**kwargs):
            self.assertFalse(kwargs["token"])
            self.assertEqual(kwargs["revision"], "a"*40)
            for name in kwargs["allow_patterns"]:
                self.assertFalse(name.endswith(".py"))
                path = Path(kwargs["local_dir"]) / name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(b"fixture")

        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            download(root, api, snapshot)
            download(root, api, snapshot)
            self.assertEqual(api.model_info.call_count, len(REPOS))
            lock = root / "base.revision.json"
            entry = json.loads(lock.read_text())
            entry["revision"] = "main"
            lock.write_text(json.dumps(entry))
            with self.assertRaises(ValueError):
                download(root, api, snapshot)

    def test_missing_weights_and_existing_files(self):
        api = Mock()
        api.model_info.return_value.sha = "b"*40
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            with self.assertRaises(RuntimeError):
                download(root, api, Mock())
        with tempfile.TemporaryDirectory() as folder:
            root = Path(folder)
            (root / "base").mkdir()
            (root / "base/existing").touch()
            with self.assertRaises(ValueError):
                download(root, api, Mock())

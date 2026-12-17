"""Download only public model artifacts. Keep revisions stable across retries."""
import json
import re
from pathlib import Path

REPOS = {
    "base": ("ai4bharat/IndicBERTv2-MLM-only", ["config.json", "tokenizer.json", "pytorch_model.bin"]),
    "e5": ("intfloat/multilingual-e5-small", ["config.json", "tokenizer.json", "model.safetensors",
                                            "modules.json", "1_Pooling/config.json"]),
}


def download(root, api, snapshot):
    root.mkdir(parents=True, exist_ok=True)
    for name, (repo, required) in REPOS.items():
        dest = root / name
        lock = root / (name + ".revision.json")
        if lock.exists():
            versions = json.loads(lock.read_text())
            if versions["repo"] != repo:
                raise ValueError("Model repository mismatch for " + name)
            revision = versions["revision"]
        else:
            if dest.exists() and any(dest.iterdir()):
                raise ValueError(f"Refusing to overwrite existing untracked model at {dest}")
            revision = api.model_info(repo, token=False).sha
        if not re.fullmatch("[a-f0-9]{40}", revision):
            raise ValueError("Invalid model revision")
        if not lock.exists():
            lock.write_text(json.dumps(dict(repo=repo, revision=revision), indent=2))
        print("Fetching", repo, revision)
        snapshot(repo_id=repo, revision=revision, token=False, local_dir=str(dest),
                 allow_patterns=required + ["tokenizer_config.json", "special_tokens_map.json",
                                             "sentence_bert_config.json", "sentencepiece.bpe.model"],
                 max_workers=2)
        for file in required:
            path = dest / file
            if not path.is_file() or not path.stat().st_size:
                raise RuntimeError("Missing model file " + str(path))


if __name__ == "__main__":
    from huggingface_hub import HfApi, snapshot_download
    download(Path(__file__).resolve().parent / "models", HfApi(), snapshot_download)

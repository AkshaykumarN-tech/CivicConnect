"""Use the same local tokenizer configuration for training and classification."""
import json
from pathlib import Path


def is_indic_wordpiece(path):
    folder = Path(path)
    config = json.loads((folder / "config.json").read_text(encoding="utf8"))
    tokenizer = json.loads((folder / "tokenizer.json").read_text(encoding="utf8"))
    return (config.get("model_type") == "bert"
            and tokenizer.get("model", {}).get("type") == "WordPiece"
            and tokenizer.get("pre_tokenizer") == {"type": "Whitespace"})


def load_tokenizer(path):
    from transformers import AutoTokenizer
    options = {"local_files_only": True}
    # This IndicBERT checkpoint has no Mistral regex splitter to replace.
    if is_indic_wordpiece(path):
        options["fix_mistral_regex"] = False
    return AutoTokenizer.from_pretrained(str(path), **options)


def verify_pair(base, trained, texts):
    original = load_tokenizer(base)
    deployed = load_tokenizer(trained)
    options = dict(padding=True, truncation=True, max_length=256)
    for start in range(0, len(texts), 32):
        batch = texts[start:start + 32]
        if dict(original(batch, **options)) != dict(deployed(batch, **options)):
            raise ValueError(f"Tokenizer output differs in batch starting at row {start + 1}")
    if not texts:
        raise ValueError("No tokenizer comparison cases")
    return len(texts)

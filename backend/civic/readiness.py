"""Report prerequisites without loading weights, contacting vendors or exposing secrets."""
import os
from importlib.util import find_spec
from pathlib import Path
from shutil import which
from .gemini import settings as gemini_settings


def integrations(enabled=True):
    rows = []

    def add(name, status):
        rows.append({"name": name, "status": status})

    for name, key, packages in [
        ("IndicBERT", "INDICBERT_PATH", ("torch", "transformers")),
        ("IndicTrans2", "INDICTRANS_PATH", ("transformers", "IndicTransToolkit")),
        ("Multilingual-E5", "E5_PATH", ("sentence_transformers",)),
        ("Whisper", "WHISPER_MODEL", ("whisper",)),
    ]:
        path = os.getenv(key)
        if not enabled and key != "WHISPER_MODEL":
            state = "Disabled by administrator"
        elif not path:
            state = "Set " + key
        elif not (Path(path).is_file() if key == "WHISPER_MODEL" else Path(path).is_dir()):
            state = "Model files missing"
        elif any(find_spec(package) is None for package in packages):
            state = "Install ML dependencies"
        else:
            state = "Configured · inference unverified"
        add(name, state)
    external, model, key, private = gemini_settings()
    if not enabled or not external:
        add("Gemini", "External processing disabled")
    elif not (key and model):
        add("Gemini", "Missing key or model")
    else:
        scope = "Public and private" if private else "Public only"
        add("Gemini", scope + " · configured · connection unverified")
    add("Evidence", "Cloudinary configured · connection unverified" if os.getenv("CLOUDINARY_URL") else "Private local storage")
    add("OCR", "Tesseract installed" if which("tesseract") else "Tesseract missing")
    add("Audio and video", "Decoders installed" if which("ffmpeg") and which("ffprobe") else "Install FFmpeg and FFprobe")
    return rows


def stage_metrics(jobs):
    counts = {}
    for steps in jobs:
        for stage, result in steps.items():
            if "ms" not in result:
                continue
            row = counts.setdefault(stage, dict(name=stage, total=0, success=0, ms=0))
            row["total"] += 1
            row["success"] += int(result["ok"])
            row["ms"] += result["ms"]
    return [dict(row, ms=round(row["ms"]/row["total"], 1)) for row in counts.values()]

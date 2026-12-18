"""Runs inside disposable containers. No access to live petitions."""
import json
import getpass
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,"/app/backend")
ROOT = Path("/app/ml/models")
REPO = "ai4bharat/indictrans2-indic-en-dist-200M"
FILES = ("config.json", "configuration_indictrans.py", "dict.SRC.json", "dict.TGT.json",
         "generation_config.json", "model.SRC", "model.TGT", "model.safetensors",
         "modeling_indictrans.py", "tokenization_indictrans.py", "tokenizer_config.json")


def fetch_snapshot(folder, token, api, download):
    lock = folder / "revision.json"
    if lock.exists():
        recorded = json.loads(lock.read_text())
        if recorded["repo"] != REPO:
            raise ValueError("Unexpected translation repository")
        revision = recorded["revision"]
    else:
        if any(folder.iterdir()):
            raise RuntimeError("Existing local snapshot found. Use --translation after reviewing it.")
        revision = api.model_info(REPO,token=token).sha
    if not re.fullmatch("[a-f0-9]{40}",revision):
        raise ValueError("Invalid snapshot revision")
    lock.write_text(json.dumps({"repo":REPO,"revision":revision}))
    download(repo_id=REPO, revision=revision, token=token, local_dir=str(folder),
             allow_patterns=list(FILES), max_workers=2)
    for name in FILES:
        path = folder / name
        if not path.is_file() or path.is_symlink() or not path.stat().st_size:
            raise ValueError("Incomplete translation snapshot")
    print("Downloaded",REPO,revision,"without executing repository code.")


def fetch_translation():
    os.environ["HF_HUB_DOWNLOAD_TIMEOUT"] = "180"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    from huggingface_hub import HfApi, snapshot_download
    if sys.stdin.isatty():
        token = getpass.getpass("Paste a Hugging Face read token (hidden), then press Enter: ").strip()
    else:
        token = sys.stdin.readline().strip()
    if not token.startswith("hf_") or any(c.isspace() for c in token):
        raise SystemExit("Expected a Hugging Face token beginning with hf_.")
    try:
        fetch_snapshot(ROOT/"indictrans",token,HfApi(),snapshot_download)
    except Exception as exc:
        status = getattr(getattr(exc, "response", None), "status_code", None)
        if status in (401,403):
            raise SystemExit("Access denied. Check the approved Hugging Face account and token read permissions.") from None
        raise SystemExit(f"Snapshot failed ({type(exc).__name__}). Check disk space, access and connection, then retry.") from None


def smoke(translate):
    import csv
    from civic.tokenization import verify_pair
    with open("/app/synthetic.csv", encoding="utf8", newline="") as stream:
        samples = [row["text"] for row in csv.DictReader(stream)]
    samples.extend(["Water leak! 12:30 — Ward 8", "தண்ணீர் இல்லை. Check pipe.",
                    "पानी नहीं है।", "నీరు లేదు.", "road " * 300])
    count = verify_pair(ROOT/"base", ROOT/"indicbert", samples)
    print("Base and trained tokenizer IDs, masks and padding agree on",count,"inputs.")
    from civic.adapters import normalize, transcribe
    import pytesseract
    from PIL import Image, ImageDraw, ImageFont
    languages = set(pytesseract.get_languages(config=""))
    if not {"eng","tam","hin","tel"}.issubset(languages):
        raise RuntimeError("Required OCR languages missing")
    image = Image.new("RGB",(760,100),"white")
    font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",42)
    ImageDraw.Draw(image).text((20,15),"Broken water pipe",font=font,fill="black")
    if "water" not in pytesseract.image_to_string(image,lang="eng+tam+hin+tel",config="--psm 7").lower():
        raise RuntimeError("OCR failed on synthetic scan")
    print("OCR sample passed. Four language packs installed.")
    with tempfile.TemporaryDirectory() as temp:
        clip = Path(temp)/"sample.wav"
        subprocess.run(["espeak-ng","-v","en-us","-s","140","-w",str(clip),
                        "There is a broken water pipe near the school. Please send a repair team."],check=True)
        text = transcribe(clip)
        print("Synthetic speech transcript:",text)
        if not any(word in text.lower() for word in ("water","school","pipe")):
            raise RuntimeError("Speech check failed")
    if translate:
        for sample in ("தண்ணீர் வரவில்லை.", "पानी नहीं आ रहा है।", "నీరు రావడం లేదు.",
                       "Water supply issue. தண்ணீர் வரவில்லை."):
            print("Translation sample:",normalize(sample)["text"])


if __name__=="__main__":
    mode = sys.argv[1]
    if mode=="voice":
        import whisper
        whisper.load_model("base",device="cpu",download_root=str(ROOT/"voice"))
        print("Loaded Whisper base.")
    elif mode=="fetch":
        fetch_translation()
    elif mode in ("check","translate"):
        smoke(mode=="translate")
    else:
        raise ValueError("Unknown setup mode")

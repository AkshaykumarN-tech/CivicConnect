"""Runs inside disposable containers. No access to live petitions."""
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

sys.path.insert(0,"/app/backend")
ROOT = Path("/app/ml/models")
REPO = "ai4bharat/indictrans2-indic-en-dist-200M"


def fetch_translation():
    from huggingface_hub import HfApi, snapshot_download
    token = os.environ.get("HF_TOKEN")
    if not token:
        raise RuntimeError("Supply a read token for the approved model in HF_TOKEN")
    folder = ROOT / "indictrans"
    lock = folder / "revision.json"
    if lock.exists():
        revision = json.loads(lock.read_text())["revision"]
    else:
        if any(folder.iterdir()):
            raise RuntimeError("Existing local snapshot found. Use --translation after reviewing it.")
        revision = HfApi().model_info(REPO,token=token).sha
        lock.write_text(json.dumps({"repo":REPO,"revision":revision}))
    if not re.fullmatch("[a-f0-9]{40}",revision):
        raise ValueError("Invalid snapshot revision")
    snapshot_download(repo_id=REPO, revision=revision, token=token, local_dir=str(folder),
                      allow_patterns=["*.json","*.py","model.SRC","model.TGT","model.safetensors"])
    print("Downloaded",REPO,revision,"without executing repository code.")


def smoke(translate):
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

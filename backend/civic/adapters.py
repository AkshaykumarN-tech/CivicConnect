import os, re, json, hashlib
from functools import lru_cache
from pathlib import Path
from .domain import DEPARTMENTS, language

class StageNotice(RuntimeError):
    """Only pass fixed, citizen-data-free messages intended for staff."""

def configured(name):
    value = os.getenv(name)
    if not value:
        raise StageNotice("Service not configured. Ask an administrator to check AI and media settings.")
    return value

@lru_cache(maxsize=1)
def classifier():
    from transformers import pipeline
    from .tokenization import load_tokenizer
    path = configured("INDICBERT_PATH")
    return pipeline("text-classification", model=path, tokenizer=load_tokenizer(path), device=-1)

def classify(text, *, issue=False):
    if not issue and len(text.split())<4:
        raise ValueError()
    rows = classifier()(text,top_k=None,truncation=True,max_length=256)
    if {r["label"] for r in rows} != set(DEPARTMENTS):
        raise ValueError()
    if any(not 0<=float(r["score"])<=1 for r in rows) or abs(sum(r["score"] for r in rows)-1)>.01:
        raise ValueError()
    return sorted([dict(name=r["label"],score=float(r["score"])) for r in rows],key=lambda r:-r["score"])

TRANSLATION_CODE = {
    "configuration_indictrans.py": "d7e4ce84efacc18981228f5071b00dba6e3bf165f8ea7bcc8ecdada8942e1a52",
    "modeling_indictrans.py": "3b02ccd83a829d061aa11bb48190962fce6725309ac6a65621595ce45a03d47f",
    "tokenization_indictrans.py": "35396cf65b9fdc21379f8bc12cd658eec32fbe5de87a25fa5f4df190c5ffc4e3",
}

def check_translation_code(path):
    folder = Path(path)
    local = {file.name:hashlib.sha256(file.read_bytes()).hexdigest()
             for file in folder.glob("*.py") if not file.is_symlink()}
    if local != TRANSLATION_CODE:
        raise StageNotice("Translation code differs from the reviewed snapshot. Review it before loading.")
    for filename, expected in [
        ("config.json", {"AutoConfig":"configuration_indictrans.IndicTransConfig",
                         "AutoModelForSeq2SeqLM":"modeling_indictrans.IndicTransForConditionalGeneration"}),
        ("tokenizer_config.json", {"AutoTokenizer":["tokenization_indictrans.IndicTransTokenizer",None]}),
    ]:
        if json.loads((folder / filename).read_text(encoding="utf8")).get("auto_map") != expected:
            raise StageNotice("Unexpected translation model entry point.")

@lru_cache(maxsize=1)
def translator():
    path = configured("INDICTRANS_PATH")
    check_translation_code(path)
    from transformers import AutoTokenizer, AutoModelForSeq2SeqLM
    try:
        from IndicTransToolkit import IndicProcessor
    except ImportError:
        from IndicTransToolkit.processor import IndicProcessor
    return (AutoTokenizer.from_pretrained(path,trust_remote_code=True,local_files_only=True,use_fast=False),
        AutoModelForSeq2SeqLM.from_pretrained(path,trust_remote_code=True,local_files_only=True,
            use_safetensors=True,attn_implementation="eager").eval(),IndicProcessor(inference=True))

def translate(text,source):
    tok,model,proc = translator()
    batch = proc.preprocess_batch([text],src_lang=source,tgt_lang="eng_Latn")
    tokens = tok(batch,return_tensors="pt")
    if tokens.input_ids.shape[-1]>250:
        raise ValueError()
    # The reviewed IndicTrans2 decoder uses legacy tuple caches.
    translated = model.generate(**tokens,max_new_tokens=255,use_cache=False,do_sample=False)
    result = proc.postprocess_batch(tok.batch_decode(translated,skip_special_tokens=True),lang="eng_Latn")[0]
    if not result.strip() or language(result)!="eng_Latn":
        raise ValueError()
    return result.strip()

def normalize(text):
    if not text.strip():
        raise ValueError()
    source = language(text)
    if source == "eng_Latn":
        return dict(source=source,text=text,note="Latin script assumed English. Check for transliteration.")
    if len(text)>1200:
        raise ValueError()
    if source=="mixed or unsupported":
        # Translate complete single-script sentences only. Keep code-switching
        # inside a sentence for the reviewer instead of guessing its meaning.
        pieces = re.split(r"(?<=[.!?।])\s+|[\r\n;]+", text.strip())
        parts = [(part, language(part)) for part in pieces if part.strip()]
        if any(lang=="mixed or unsupported" for _,lang in parts) or len(parts)>12:
            raise ValueError()
        normalized = " ".join(part if lang=="eng_Latn" else translate(part,lang) for part,lang in parts)
        return dict(source="mixed",text=normalized,note="Translated by sentence. Check all languages against the original.")
    return dict(source=source,text=translate(text,source),note="Machine translation. Verify against original.")

@lru_cache(maxsize=1)
def speech_model(weights):
    import whisper
    return whisper.load_model(weights,device="cpu")

def transcribe(path):
    weights = configured("WHISPER_MODEL")
    if not Path(weights).is_file():
        raise ValueError("Local speech model missing")
    result = speech_model(weights).transcribe(str(path),fp16=False,task="transcribe",
                                               condition_on_previous_text=False,temperature=0)
    text = result["text"].strip()
    segments = result.get("segments",[])
    if not text or (segments and all(s.get("no_speech_prob",0) > 0.8 for s in segments)):
        raise ValueError("No clear speech")
    return text

@lru_cache(maxsize=1)
def encoder():
    from sentence_transformers import SentenceTransformer
    return SentenceTransformer(configured("E5_PATH"),local_files_only=True)

def embed(text):
    return encoder().encode("query: "+text,normalize_embeddings=True).tolist()


def summarize(text):
    from .gemini import settings, request_summary, Disabled
    enabled, model, key, _ = settings()
    if not enabled:
        raise StageNotice("External summaries are disabled. Review the original petition.")
    try:
        return request_summary(text, model, key)
    except Disabled as error:
        raise StageNotice(str(error)) from None

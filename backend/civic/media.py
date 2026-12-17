import os, io, hashlib, tempfile, subprocess, json, uuid, math
from pathlib import Path
from datetime import timedelta
from django.core.files.base import ContentFile
from django.core.files.storage import default_storage
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError
from .models import PetitionMedia,Q

FORMATS={"image/jpeg":"jpg","image/png":"png","application/pdf":"pdf","audio/wav":"wav","audio/x-wav":"wav","audio/mpeg":"mp3","audio/webm":"webm","video/webm":"webm","video/mp4":"mp4","audio/mp4":"m4a"}

def pdf(data):
    from pypdf import PdfReader
    if not data.startswith(b"%PDF") or any(x in data for x in (b"/JavaScript",b"/Launch",b"/EmbeddedFile",b"/OpenAction")):
        raise ValueError()
    doc=PdfReader(io.BytesIO(data),strict=True)
    if doc.is_encrypted or not 1<=len(doc.pages)<=20:
        raise ValueError()
    return doc

def validate(file):
    if file.content_type not in FORMATS or not 0<file.size<=int(os.getenv("MAX_MB","25"))*1048576:
        raise ValidationError("Unsupported type or size.")
    data=file.read()
    mime=file.content_type
    kind=mime.split("/")[0]
    try:
        if kind=="image":
            from PIL import Image
            with Image.open(io.BytesIO(data)) as im:
                if Image.MIME[im.format]!=mime or im.width*im.height>24000000:
                    raise ValueError()
                im.verify()
            Image.open(io.BytesIO(data)).load()
        elif kind=="application":
            pdf(data)
            kind="document"
        else:
            with tempfile.TemporaryDirectory() as folder:
                path=Path(folder)/("input."+FORMATS[mime])
                path.write_bytes(data)
                safe=["-protocol_whitelist","file","-format_whitelist","mov,matroska,webm,wav,mp3"]
                info=json.loads(subprocess.check_output(["ffprobe","-v","error",*safe,"-show_format","-show_streams","-of","json",str(path)],timeout=12,stderr=subprocess.DEVNULL))
                expected={"mp4":"mov","m4a":"mov","webm":"matroska","wav":"wav","mp3":"mp3"}[FORMATS[mime]]
                if expected not in info["format"]["format_name"].split(",") or kind not in [s["codec_type"] for s in info["streams"]]:
                    raise ValueError()
                seconds=int(os.getenv("MAX_SECONDS","120"))
                if any(s.get("width",0)*s.get("height",0)>9000000 for s in info["streams"]):
                    raise ValueError()
                result=subprocess.check_output(["ffmpeg","-v","error","-xerror",*safe,"-i",str(path),"-t",str(seconds+1),"-progress","pipe:1","-f","null","-"],timeout=45,stderr=subprocess.DEVNULL)
                duration=max(int(line.split(b"=")[1]) for line in result.splitlines() if line.startswith(b"out_time_us="))/1e6
                if not 0<duration<=seconds:
                    raise ValueError()
    except Exception:
        raise ValidationError("Unreadable file, incorrect format, duration exceeded or decoder unavailable.")
    return data,kind,mime,hashlib.sha256(data).hexdigest()

def save(p,item):
    data,kind,mime,digest=item
    key="civic/"+uuid.uuid4().hex+"."+FORMATS[mime]
    cloud=bool(os.getenv("CLOUDINARY_URL"))
    try:
        if cloud:
            import cloudinary.uploader
            key=cloudinary.uploader.upload(data,resource_type="raw",type="authenticated",public_id=key,overwrite=False,timeout=30)["public_id"]
        else:
            key=default_storage.save(key,ContentFile(data))
    except Exception:
        raise ValidationError("Evidence storage unavailable. Your draft is saved. Retry upload.")
    return PetitionMedia.objects.create(petition=p,key=key,kind=kind,mime=mime,digest=digest,cloud=cloud,
        state="READY" if kind=="video" else "QUEUED")

def discard(m):
    if m.cloud:
        import cloudinary.uploader
        cloudinary.uploader.destroy(m.key,resource_type="raw",type="authenticated",invalidate=True)
    else:
        default_storage.delete(m.key)

def read(m):
    if m.cloud:
        import requests, cloudinary.utils
        url=cloudinary.utils.cloudinary_url(m.key,resource_type="raw",type="authenticated",secure=True,sign_url=True)[0]
        r=requests.get(url,timeout=30)
        r.raise_for_status()
        data=r.content
    else:
        with default_storage.open(m.key,"rb") as stream:
            data=stream.read()
    if hashlib.sha256(data).hexdigest()!=m.digest:
        raise ValueError()
    return data

def extract_one():
    with transaction.atomic():
        m=PetitionMedia.objects.select_for_update(skip_locked=True).filter(Q(state="QUEUED")|Q(state="READING",updated__lt=timezone.now()-timedelta(minutes=20))).first()
        if not m:
            return False
        m.state="READING"
        m.save()
    try:
        data=read(m)
        if m.kind=="audio":
            from .adapters import transcribe
            with tempfile.TemporaryDirectory() as d:
                path=Path(d)/("clip."+FORMATS[m.mime])
                path.write_bytes(data)
                result=transcribe(path)
        else:
            from PIL import Image
            import pytesseract
            def ocr(image):
                return pytesseract.image_to_string(image,timeout=20,lang=os.getenv("OCR_LANG","eng"))
            if m.kind=="document":
                import pypdfium2
                doc=pypdfium2.PdfDocument(data)
                result=""
                for i,page in enumerate(pdf(data).pages):
                    result+=(page.extract_text() or "").strip() or ocr(doc[i].render(scale=min(2,2400/max(doc[i].get_size()))).to_pil())
                    result+="\n"
            else:
                result=ocr(Image.open(io.BytesIO(data)))
        if not result.strip():
            raise ValueError()
        m.extracted=result.strip()[:8000]
        m.state="READY"
    except Exception:
        m.state="FAILED"
    PetitionMedia.objects.filter(pk=m.pk).update(state=m.state,extracted=m.extracted,updated=timezone.now())
    return True

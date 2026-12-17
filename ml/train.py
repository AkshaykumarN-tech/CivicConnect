"""Train an IndicBERT classifier on the confirmed synthetic split."""
from pathlib import Path
import os,sys,json,hashlib
import pandas as pd
import torch
from transformers import AutoTokenizer, AutoModelForSequenceClassification, set_seed

root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"backend"))
from civic.domain import DEPARTMENTS

def train():
    from validate import validate
    from dotenv import load_dotenv
    load_dotenv(root/".env")
    validate()
    set_seed(741)
    device="cuda" if torch.cuda.is_available() else "cpu"
    path=os.environ["INDICBERT_BASE"]
    tokenizer=AutoTokenizer.from_pretrained(path,local_files_only=True)
    model=AutoModelForSequenceClassification.from_pretrained(path,local_files_only=True,num_labels=len(DEPARTMENTS),
        id2label=dict(enumerate(DEPARTMENTS)),label2id={d:i for i,d in enumerate(DEPARTMENTS)}).to(device)
    # Keep the large multilingual vocabulary and early layers frozen for CPU training.
    model.base_model.requires_grad_(False)
    for layer in model.base_model.encoder.layer[-2:]:
        layer.requires_grad_(True)
    if getattr(model.base_model,"pooler",None) is not None:
        model.base_model.pooler.requires_grad_(True)
    optimizer=torch.optim.AdamW([
        dict(params=[p for p in model.base_model.parameters() if p.requires_grad],lr=3e-5),
        dict(params=model.classifier.parameters(),lr=3e-4),
    ])
    def batches(split):
        df=pd.read_csv(root/f"data/processed/{split}.csv")
        if split=="train":
            df=df.sample(frac=1)
        for i in range(0,len(df),8):
            b=df.iloc[i:i+8]
            yield tokenizer(list(b.text),padding=True,truncation=True,max_length=256,return_tensors="pt").to(device),torch.tensor([DEPARTMENTS.index(d) for d in b.department],device=device)
    dest=root/"ml/models/indicbert"
    marker=dest/"training.json"
    if dest.exists() and any(dest.iterdir()) and not marker.exists() and not (dest/".training").exists():
        raise RuntimeError("Existing classifier directory is not managed by this trainer.")
    dest.mkdir(exist_ok=True,parents=True)
    (dest/".training").touch()
    best=-1
    history=[]
    for epoch in range(5):
        model.train()
        for inputs,labels in batches("train"):
            optimizer.zero_grad()
            model(**inputs,labels=labels).loss.backward()
            optimizer.step()
        model.eval()
        with torch.no_grad():
            score=sum((model(**inputs).logits.argmax(1)==labels).sum().item() for inputs,labels in batches("validation"))
        print(epoch,score,"validation examples correct")
        history.append(score)
        if score>best:
            best=score
            model.save_pretrained(dest,safe_serialization=True)
            tokenizer.save_pretrained(dest)
    hashes={name:hashlib.sha256((root/f"data/processed/{name}.csv").read_bytes()).hexdigest()
            for name in ("train","validation")}
    marker.write_text(json.dumps(dict(seed=741,validation_correct=history,
                                      best_epoch=history.index(best)+1,hashes=hashes),indent=2))
    (dest/".training").unlink()
if __name__=="__main__":
    train()

import os,sys,time,json
from pathlib import Path
from dotenv import load_dotenv
from validate import validate
import pandas as pd
from sklearn.metrics import classification_report,ConfusionMatrixDisplay
import matplotlib.pyplot as plt
root=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(root/"backend"))
from civic.domain import assess,cosine
from civic.adapters import classify,embed
load_dotenv(root/".env")
validate()
folder=root/"data/processed"
out=root/"ml/evaluation"
out.mkdir(exist_ok=True)
test=pd.read_csv(folder/"test.csv").set_index("id")
report={}
def evaluate(name,labels,fn):
    start=time.perf_counter()
    try:
        values=[fn(i) for i in labels.index]
        elapsed=time.perf_counter()-start
        report[name]=dict(metrics=classification_report(labels,values,output_dict=True,zero_division=0),
            mean_ms=elapsed*1000/len(labels),errors=[str(i) for i,v in zip(labels.index,values) if v!=labels[i]])
        ConfusionMatrixDisplay.from_predictions(labels,values,xticks_rotation="vertical",cmap="Greens")
        plt.tight_layout()
        plt.savefig(out/(name+".png"))
        plt.close()
    except Exception as e:
        report[name]={"unavailable":type(e).__name__}
        print(name,"evaluation failed:",e,file=sys.stderr)
evaluate("urgency",test.urgency,lambda i:assess(test.text[i])["level"])
evaluate("department",test.department,lambda i:classify(test.text[i])[0]["name"])
pairs=pd.read_csv(folder/"duplicate_pairs.csv").query("split == 'test'").copy()
vectors={}
def vector(i):
    if i not in vectors:
        vectors[i]=embed(test.text[i])
    return vectors[i]
def predict(i):
    score=cosine(vector(pairs.left[i]),vector(pairs.right[i]))
    pairs.loc[i,"score"]=score
    return int(score>=float(os.getenv("MATCH_THRESHOLD",".84")))
evaluate("duplicates",pairs.duplicate,predict)
pairs.to_csv(out/"matches.csv")
(out/"results.json").write_text(json.dumps(report,indent=2))
for task, result in report.items():
    if "metrics" in result:
        print(task, "accuracy",result["metrics"].get("accuracy"),"macro F1",result["metrics"]["macro avg"]["f1-score"])
if any("unavailable" in task for task in report.values()):
    raise SystemExit("Evaluation incomplete. See errors above.")

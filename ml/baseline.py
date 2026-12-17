"""Offline evaluation of the deployed English urgency rules, without translation."""
import csv
import json
from collections import Counter
from html import escape
from pathlib import Path
from statistics import mean
from time import perf_counter

from validate import ROOT, read, validate
from civic.domain import assess, language, LEVELS


def ratio(n, d):
    return n / d if d else 0


def evaluate():
    validate()
    rows = read(ROOT / "data/processed/test.csv")
    output = ROOT / "ml/evaluation"
    output.mkdir(exist_ok=True)
    matrix = Counter()
    results = []
    started = perf_counter()
    for row in rows:
        text = row["text"]
        prediction = assess(text)
        expected, actual = row["urgency"], prediction["level"]
        matrix[expected, actual] += 1
        results.append(dict(id=row["id"], language=row["language"], script=language(text),
                            expected=expected, actual=actual, title=row["title"],
                            evidence=" | ".join(prediction["evidence"])))
    elapsed = (perf_counter()-started)*1000/len(rows)
    metrics = {}
    for level in LEVELS:
        tp = matrix[level, level]
        support = sum(n for (a,b),n in matrix.items() if a == level)
        predicted = sum(n for (a,b),n in matrix.items() if b == level)
        metrics[level] = dict(precision=ratio(tp, predicted), recall=ratio(tp, support),
                              f1=ratio(2*tp, support+predicted), support=support)
    errors = [r for r in results if r["actual"] != r["expected"]]
    summary = dict(total=len(rows), correct=len(rows)-len(errors), unknown=sum(r["actual"]=="UNKNOWN" for r in results),
                   accuracy=1-len(errors)/len(rows), mean_ms=elapsed,
                   macro={k:mean(m[k] for m in metrics.values()) for k in ("precision","recall","f1")},
                   classes=metrics, confusion={a:{b:matrix[a,b] for b in (*LEVELS,"UNKNOWN")} for a in LEVELS})
    (output/"baseline.json").write_text(json.dumps(summary,indent=2),encoding="utf8")
    with (output/"urgency_predictions.csv").open("w",encoding="utf8",newline="") as stream:
        writer=csv.DictWriter(stream,fieldnames=results[0])
        writer.writeheader()
        writer.writerows(results)

    def table(headers, body):
        cells = lambda data,tag: "<tr>"+"".join(f"<{tag}>{escape(str(x))}</{tag}>" for x in data)+"</tr>"
        return "<table>"+cells(headers,"th")+"".join(cells(row,"td") for row in body)+"</table>"

    html = """<!doctype html><html lang="en"><meta charset="utf-8">
    <meta name="viewport" content="width=device-width,initial-scale=1">
    <title>CivicConnect · Urgency evaluation</title>
    <style>body{font:16px/1.5 system-ui;color:#16352d;max-width:980px;margin:auto;padding:4vw}
    h1{font-size:2.5rem;line-height:1.1}h2{margin-top:2em}table{border-collapse:collapse;width:100%;display:block;overflow:auto}
    td,th{text-align:left;padding:10px 15px;border-bottom:1px solid #c9dcd5}th{background:#e0f3eb}
    strong{color:#086749}progress{width:100%;accent-color:#086749}</style>
    <body><strong>CivicConnect / HackNorth 1.3</strong><h1>Urgency rules on held-out petitions</h1>
    <p>English phrase matching on original synthetic text. Translation and learned models were not used.
    Each of the 24 issue groups contributes three related reports. Unknown predictions count as errors.</p>"""
    html += f"""<h2>{summary['correct']} of {len(rows)} correct · {summary['accuracy']:.1%} accuracy</h2>
    <progress max="1" value="{summary['accuracy']}" aria-label="Accuracy"></progress>
    <p>{summary['unknown']} unknown · {summary['macro']['f1']:.1%} macro F1 across four target classes</p>"""
    html += table(["Class","Precision","Recall","F1","Support"],
                  [[level,*[f"{m[k]:.1%}" for k in ("precision","recall","f1")],m["support"]] for level,m in metrics.items()])
    html += "<h2>Expected rows and predicted columns</h2>"+table(["Expected",*LEVELS,"UNKNOWN"],
            [[a,*scores.values()] for a,scores in summary["confusion"].items()])
    html += "<h2>Language slices</h2><p>Small non-English slices exercise fallback behavior only.</p>"
    slices=[]
    for lang in sorted({r["language"] for r in results}):
        subset=[r for r in results if r["language"]==lang]
        slices.append([lang,len(subset),sum(r["expected"]==r["actual"] for r in subset),sum(r["actual"]=="UNKNOWN" for r in subset)])
    html += table(["Language","Reports","Correct","Unknown"],slices)
    html += "<h2>Errors for review</h2>"+table(["Reference","Title","Expected","Predicted","Matched evidence"],
            [[r[k] or "—" for k in ("id","title","expected","actual","evidence")] for r in errors])
    (output/"urgency.html").write_text(html+"</body></html>",encoding="utf8")
    print(json.dumps(summary))


if __name__ == "__main__":
    evaluate()

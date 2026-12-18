"""Reproducible offline checks and optional local-model diagnostics."""
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / 'backend'))
from civic.domain import DEPARTMENTS, LEVELS, language, assess, choose
from civic.adapters import normalize, classify

SCRIPTS = ('tam_Taml', 'hin_Deva', 'tel_Telu')


def read(path, delimiter=','):
    with path.open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream, delimiter=delimiter))


def cases():
    rows = read(ROOT / 'data/multilingual_cases.tsv', '\t')
    pairs = {(r['department'], r['urgency']) for r in rows}
    if len(rows) != 24 or pairs != {(d,l) for d in DEPARTMENTS for l in LEVELS}:
        raise ValueError('Expected one scenario per department and urgency combination')
    previous = {' '.join(r['text'].split()).casefold() for r in read(ROOT / 'data/processed/processed_petitions.csv')}
    seen = set()
    for index, row in enumerate(rows, 1):
        for source in ('english', *SCRIPTS):
            text = row[source].strip()
            expected = 'eng_Latn' if source == 'english' else source
            key = ' '.join(text.split()).casefold()
            if language(text) != expected or key in previous or key in seen:
                raise ValueError(f'Check scenario {index} in {source}')
            seen.add(key)
            yield dict(group=index, source=expected, text=text, department=row['department'], urgency=row['urgency'])


def urgency_metrics(rows):
    confusion = {level: Counter() for level in LEVELS}
    errors = []
    for r in rows:
        prediction = assess(r['text'])['level']
        confusion[r['urgency']][prediction] += 1
        if prediction != r['urgency']:
            errors.append(dict(id=r.get('id',r.get('group')), expected=r['urgency'], predicted=prediction))
    return dict(count=len(rows), correct=len(rows)-len(errors), confusion=confusion, errors=errors)


def evaluate_models(samples, normalize_fn=normalize, classify_fn=classify):
    scores = {}
    details = []
    english = {r['group']: r['text'] for r in samples if r['source']=='eng_Latn'}
    for r in samples:
        s = scores.setdefault(r['source'],dict(total=0, normalized=0, department_correct=0,
            urgency_correct=0, routed=0, routed_correct=0, failures=0))
        s['total'] += 1
        detail = dict(r)
        try:
            text = normalize_fn(r['text'])['text']
            s['normalized'] += 1
            level = assess(text)['level']
            s['urgency_correct'] += int(level == r['urgency'])
            detail.update(translation=text, predicted_urgency=level)
            predictions = classify_fn(text)
            target = choose(predictions,.75)
            s['department_correct'] += int(predictions[0]['name']==r['department'])
            s['routed'] += int(target is not None)
            s['routed_correct'] += int(target==r['department'])
            detail.update(top=predictions[0], route=target)
        except Exception as exc:
            detail['failure'] = type(exc).__name__
            s['failures'] += 1
        if r['source']!='eng_Latn':
            detail['english_reference'] = english[r['group']]
        details.append(detail)
    mixed = []
    for r in samples:
        if r['source']=='eng_Latn' or (r['group']-1)%4:
            continue
        # Separate sentences should translate but stay in manual review.
        # An intra-sentence switch must not be routed automatically.
        for separated in (True,False):
            example = ('Please inspect. ' if separated else 'Please inspect ') + r['text']
            try:
                result = normalize_fn(example)
                passed = separated and result['source']=='mixed'
            except ValueError:
                passed = not separated
            except Exception:
                passed = False
            mixed.append(dict(group=r['group'],source=r['source'],separated=separated,passed=passed))
    return dict(metrics=scores, details=details, mixed=mixed)


def replay(folder):
    """Compare on previously inspected translations, without calling any model."""
    data=json.loads((folder/'phase6_models.json').read_text(encoding='utf8'))
    comparison={}
    for r in data['details']:
        summary=comparison.setdefault(r['source'],dict(total=0,before=0,after=0,regressions=[],misses=[]))
        summary['total']+=1
        before=r.get('predicted_urgency')==r['urgency']
        after=assess(r.get('translation',''))['level']==r['urgency']
        summary['before']+=int(before)
        summary['after']+=int(after)
        if before and not after:
            summary['regressions'].append(r['group'])
        if not after:
            summary['misses'].append(r['group'])
    print(json.dumps(comparison,indent=2))
    (folder/'phase6_replay.json').write_text(json.dumps(comparison,indent=2),encoding='utf8')


def main():
    if '--replay' in sys.argv:
        return replay(ROOT/'ml/evaluation')
    samples=list(cases())
    report={split:urgency_metrics(read(ROOT / f'data/processed/{split}.csv'))
            for split in ('train','validation','test')}
    report['english_controls']=urgency_metrics([r for r in samples if r['source']=='eng_Latn'])
    report['script_counts']=Counter(r['source'] for r in samples)
    for key, item in report.items():
        if 'correct' in item:
            print(key,item['correct'],'/',item['count'],'critical hits',item['confusion']['CRITICAL']['CRITICAL'])
    print('Script checks',dict(report['script_counts']))
    folder=ROOT/'ml/evaluation'
    folder.mkdir(parents=True,exist_ok=True)
    if '--models' in sys.argv:
        data=evaluate_models(samples)
        print(json.dumps(data['metrics'],indent=2))
        print('Mixed-language safeguards',sum(row['passed'] for row in data['mixed']),'/',len(data['mixed']))
        (folder/'phase6_models.json').write_text(json.dumps(data,indent=2,ensure_ascii=False),encoding='utf8')
        if not all(row['passed'] for row in data['mixed']):
            raise SystemExit('Mixed-language checks failed. Inspect phase6_models.json.')
        if any(v['normalized']==0 or v['failures']==v['total'] for v in data['metrics'].values()):
            raise SystemExit('One or more language groups could not be evaluated. Inspect phase6_models.json.')
    else:
        (folder/'phase6_offline.json').write_text(json.dumps(report,indent=2),encoding='utf8')


if __name__=='__main__':
    main()

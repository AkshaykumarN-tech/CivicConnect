"""Select E5 cutoffs on validation only. Never modify live settings."""
import json
import math


def measure(rows, threshold):
    tp = fp = tn = fn = 0
    for label, score in rows:
        if score >= threshold:
            if label:
                tp += 1
            else:
                fp += 1
        elif label:
            fn += 1
        else:
            tn += 1
    return dict(threshold=threshold, tp=tp, fp=fp, tn=tn, fn=fn,
                precision=tp / max(1, tp + fp), recall=tp / max(1, tp + fn),
                f1=2 * tp / max(1, 2 * tp + fp + fn))


def choose(rows):
    if {y for y, _ in rows} != {0, 1} or any(not math.isfinite(s) for _, s in rows):
        raise ValueError("Both classes and finite validation scores are required")
    # Admin settings accept three decimals. Prefer fewer false alerts on ties.
    return max((measure(rows, n / 1000) for n in range(1001)),
               key=lambda row: (row["f1"], row["precision"], row["threshold"]))


def score_pairs(split, records, pairs, encode, similarity):
    texts = {r["id"]: r["text"] for r in records}
    cache = {}
    def vector(key):
        if key not in cache:
            cache[key] = encode(texts[key])
        return cache[key]
    return [(int(p["duplicate"]), similarity(vector(p["left"]), vector(p["right"])))
            for p in pairs if p["split"] == split]


def main():
    from validate import ROOT, read, validate
    from civic.adapters import embed
    from civic.domain import cosine
    validate()
    folder = ROOT / "data/processed"
    pairs = read(folder / "duplicate_pairs.csv")
    def scores(split):
        return score_pairs(split, read(folder / (split + ".csv")), pairs, embed, cosine)
    validation = scores("validation")
    chosen = choose(validation)
    print("Validation selection", chosen, flush=True)
    test = scores("test")
    result = {"validation": chosen, "original_test": measure(test, 0.84),
              "followup_test": measure(test, chosen["threshold"])}
    output = ROOT / "ml/evaluation/calibration.json"
    output.parent.mkdir(exist_ok=True)
    output.write_text(json.dumps(result, indent=2))
    print(json.dumps(result, indent=2))
    print("Live threshold unchanged. Review the error counts before applying a value in Administration.")


if __name__ == "__main__":
    main()

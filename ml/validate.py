"""Reject split leakage and inconsistent labels before training or evaluation."""
import csv
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))
from civic.domain import DEPARTMENTS, LEVELS


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def check_pairs(records, pairs):
    seen = set()
    counts = Counter()
    for pair in pairs:
        left, right = pair["left"], pair["right"]
        key = tuple(sorted((left, right)))
        if left == right or key in seen:
            raise ValueError("Repeated or self-referencing pair")
        seen.add(key)
        a, b = records[left], records[right]
        if a["split"] != b["split"] or a["split"] != pair["split"]:
            raise ValueError("Pair crosses split boundaries")
        expected = int(a["group"] == b["group"])
        if str(expected) != pair["duplicate"]:
            raise ValueError("Duplicate label disagrees with issue group")
        counts[(pair["split"], expected)] += 1
    return counts


def validate(folder=ROOT / "data/processed"):
    records, groups, texts = {}, {}, {}
    splits = ("train", "validation", "test")
    for split in splits:
        rows = read(folder / (split + ".csv"))
        if {r["department"] for r in rows} != set(DEPARTMENTS):
            raise ValueError("Department coverage mismatch in " + split)
        if {r["urgency"] for r in rows} != set(LEVELS):
            raise ValueError("Urgency coverage mismatch in " + split)
        for row in rows:
            key = row["id"]
            text = " ".join(row["text"].casefold().split())
            if not key or key in records or not row["group"] or not text:
                raise ValueError("Missing data or repeated ID in " + split)
            group = (split, row["department"], row["urgency"], row["location"])
            if groups.setdefault(row["group"], group) != group:
                raise ValueError("Group leakage or inconsistent labels in " + split)
            if texts.setdefault(text, split) != split:
                raise ValueError("Text leakage in " + split)
            records[key] = dict(row, split=split)
    if len(records) < 200:
        raise ValueError("At least 200 synthetic records required")
    counts = check_pairs(records, read(folder / "duplicate_pairs.csv"))
    for split in splits:
        if not counts[split, 0] or not counts[split, 1]:
            raise ValueError("Both pair classes required in " + split)
    print(f"Validated {len(records)} records, {len(groups)} groups, {sum(counts.values())} pairs")


if __name__ == "__main__":
    validate()

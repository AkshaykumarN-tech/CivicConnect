"""Independently score reported issues using the single-label classifier."""
import re
from .domain import choose, DEPARTMENTS

# A department mention alone (e.g. "near School Road") is not evidence.
SUBJECTS = dict(zip(DEPARTMENTS, [
    r"water|pipeline|tap|pipes?|supply|borewell",
    r"roads?|streets?|bridges?|footpaths?|potholes?|pavement|sidewalk|highway",
    r"electric\w*|power|wires?|transformer|street\s*lights?|voltage",
    r"drains?|drainage|sewers?|sewage|garbage|waste|rubbish|trash|sanitation",
    r"fever|illness|disease|mosquitoes|dengue|hospital|clinic|outbreak",
    r"police|safety|crime|theft|robbery|harassment|attack|violence|threats?",
]))
PROBLEM = re.compile(
    r"\b(?:leak\w*|damage\w*|crack\w*|break\w*|burst|broken|block\w*|overflow\w*|"
    r"flood\w*|potholes?|collapse\w*|unsafe|missing|outage\w*|exposed|sparking|"
    r"failed|failure|not working|no supply|no water|no power|shortage|cut|"
    r"uncollected|dump\w*|accumulat\w*|piling|fever|disease|outbreak|illness|"
    r"dengue|theft|robbery|harassment|attack|violence|threats?)\b", re.I)
SPLIT = re.compile(r"[\n.!?;,]+|\b(?:and|also|because|caus(?:es|ing|ed)|resulting in|so|which)\b", re.I)


def issue_parts(text):
    parts = {}
    # Separate cause and damage even when the sentence has no conjunction.
    text = re.sub(r"\b(leakage|leak|overflow|flooding)\s+(?:has\s+)?(damaged|blocked|flooded)\b",
                  r"\1; \2",text,flags=re.I)
    for raw in SPLIT.split(text):
        part = re.sub(r"^(?:due to (?:this|that)|therefore|as a result)\s+", "", raw.strip(), flags=re.I)
        if not PROBLEM.search(part) or re.search(
            r"\b(?:not(?! working)|never|without|no(?! water| power| supply)|might|could|if|already repaired|fixed|resolved)\b",part,re.I):
            continue
        subjects = [name for name, pattern in SUBJECTS.items() if re.search(r"\b(?:"+pattern+r")\b",part,re.I)]
        if len(subjects)==1:
            parts.setdefault(subjects[0],part)
    return parts if len(parts)>1 else {}


def issue_scores(text, classify):
    scores=[]
    for subject,part in issue_parts(text).items():
        predictions=classify(part)
        # Keep only the independent winner and runner-up, never combine scores.
        scores.append(dict(subject=subject,predictions=predictions[:2]))
    return scores


def qualified(scores, threshold):
    result={}
    for item in scores:
        winner=choose(item["predictions"],max(.75,float(threshold)))
        if winner and winner==item["subject"]:
            result[winner]=item["predictions"][0]["score"]
    return result

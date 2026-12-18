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
SPLIT = re.compile(r"[\n.!?;,]+|\b(?:and|also|because|caus(?:es|ing|ed)|resulting in|so|which|due to)\b", re.I)
ROAD, DRAIN = DEPARTMENTS[1], DEPARTMENTS[3]
ROAD_DAMAGE = re.compile(
    r"\b(?:roads?(?: surface)? (?:(?:is|was|got|has been|are|were|badly|severely) )*damage[d]?"
    r"|damaged (?:the )?roads?|damage to (?:the )?roads?)\b", re.I)
DRAINAGE = re.compile(r"\b(?:drainage|drains?|sewage|sewers?)\b", re.I)
UNCERTAIN = re.compile(
    r"\b(?:not(?! working)|never|without|no(?! water| power| supply)|might|may|could|if|"
    r"prevent\w*|risk of|already repaired|fixed|resolved)\b", re.I)


def issue_parts(text):
    parts = {}
    # Preserve the consequence as a separate classifier input even when the
    # cause is only a noun phrase, e.g. "road damage due to drainage".
    for sentence in re.split(r"[\n.!?;]+",text):
        sentence = " ".join(sentence.split())
        if UNCERTAIN.search(sentence) or not ROAD_DAMAGE.search(sentence):
            continue
        drain = DRAINAGE.search(sentence)
        if drain and re.search(r"\b(?:due to|because of|caused by|causing|causes|caused|resulting in|from)\b",sentence,re.I):
            # Keep the actual drainage description if one is available.
            parts[DRAIN] = drain.group()
            parts[ROAD] = "road got damaged"
    # Separate cause and damage even when the sentence has no conjunction.
    text = re.sub(r"\b(leakage|leak|overflow|flooding)\s+(?:has\s+)?(damaged|blocked|flooded)\b",
                  r"\1; \2",text,flags=re.I)
    for raw in SPLIT.split(text):
        part = re.sub(r"^(?:due to (?:this|that)|therefore|as a result)\s+", "", raw.strip(), flags=re.I)
        if not PROBLEM.search(part) or UNCERTAIN.search(part):
            continue
        subjects = [name for name, pattern in SUBJECTS.items() if re.search(r"\b(?:"+pattern+r")\b",part,re.I)]
        if len(subjects)==1:
            name=subjects[0]
            if name==DRAIN and DRAINAGE.fullmatch(parts.get(name,"")):
                parts[name]=part
            else:
                parts.setdefault(name,part)
    if DRAIN in parts and ROAD in parts and ROAD_DAMAGE.search(parts[ROAD]):
        parts[ROAD]="road got damaged"
    return parts if len(parts)>1 else {}


def issue_scores(text, classify):
    scores=[]
    for subject,part in issue_parts(text).items():
        # A bare cause has no independent fault description to score.
        predictions=[] if DRAINAGE.fullmatch(part) else classify(part)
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

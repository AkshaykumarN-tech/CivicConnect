import re
from math import isfinite

DEPARTMENTS = ["Water Supply","Roads and Infrastructure","Electricity","Sanitation and Waste Management","Public Health","Police and Public Safety"]
LEVELS = ("LOW","MEDIUM","HIGH","CRITICAL")
NEXT = {
    "DRAFT":["SUBMITTED"], "SUBMITTED":["PROCESSING"], "PROCESSING":["UNDER_REVIEW"],
    "UNDER_REVIEW":["ASSIGNED","REJECTED"], "ASSIGNED":["IN_PROGRESS","REJECTED"],
    "IN_PROGRESS":["AWAITING_INFORMATION","RESOLVED","REJECTED"],
    "AWAITING_INFORMATION":["IN_PROGRESS","REJECTED"], "RESOLVED":["CLOSED"],
}
CONTACT = re.compile(r"@|https?://|www\.|(?:\d[\s().+-]*){7}|(?:my name is|my address|house no|flat no|aadhaar|phone number)\b",re.I)

def language(text):
    scripts = [k for k,r in {"tam_Taml":"[஀-௿]","hin_Deva":"[ऀ-ॿ]","tel_Telu":"[ఀ-౿]","eng_Latn":"[a-zA-Z]"}.items() if re.search(r,text)]
    if len(scripts)!=1 or any(c.isalpha() and not re.match("[a-zA-Z஀-௿ऀ-ॿఀ-౿]",c) for c in text):
        return "mixed or unsupported"
    return scripts[0]

def assess(text):
    rules = [
        ("CRITICAL",r"exposed (?:live )?(?:electric(?:al)? )?wires?|live wire|immediate (?:danger|threat)|electrocut\w*|building collapse|armed attack|toxic gas"),
        ("HIGH",r"deep pothole|major (?:road )?damage|sparking|sewage overflow|unsafe drinking water|blocked ambulance|outbreak|[0-9]+ (?:days|weeks)|hundreds|\d{3,} (?:people|homes|families)"),
        ("MEDIUM",r"repeated\w*|every day|again|pothole|disruption|leaking|accumulation|broken|blocked|outage"),
        ("LOW",r"minor|small|routine|faded|cosmetic|maintenance|repaint")
    ]
    found = []
    for label,pattern in rules:
        for match in re.finditer(r"\b(?:"+pattern+r")\b",text,re.I):
            if not re.search(r"\b(?:no|not|without|never)\s+(?:any\s+)?$",text[:match.start()],re.I):
                found.append((label,match.group()))
    level = found[0][0] if found else "UNKNOWN"
    return dict(level=level, evidence=[v for _,v in found[:5]],certainty="limited" if len(set(l for l,_ in found))!=1 else "rule match",
        explanation=("Reported indicator: "+found[0][1]+". Severity is unverified." if found else "Insufficient evidence to assess severity."),
        review=True)

def choose(predictions,threshold):
    if not predictions or any(not isfinite(p["score"]) or not 0<=p["score"]<=1 for p in predictions):
        return None
    best = predictions[0]
    if best["score"] >= threshold and (len(predictions)<2 or best["score"]-predictions[1]["score"]>=0.15):
        return best["name"]

def cosine(a,b):
    if not a or len(a)!=len(b) or not all(map(isfinite,a+b)):
        raise ValueError("Invalid vectors")
    if not any(a) or not any(b):
        raise ValueError("Zero vector")
    return sum(x*y for x,y in zip(a,b))/(sum(x*x for x in a)*sum(y*y for y in b))**.5

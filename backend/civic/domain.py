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

# Ordered by severity. Only evidence in the report can raise priority.
URGENCY_PATTERNS = [
    ("CRITICAL", r"(?:footbridge|bridge|tank|wall|tower|building|roof)\s+(?:(?:is|are|has|in|a|state|of|going|to|about|now)\s+){0,7}(?:collapses|collapsing|collapsed|collapse|falling|fall on|fall onto)|"
     r"(?:power lines?|electrical cables?|current wires?|electric wires?)\s+(?:(?:is|are|lying|fallen|in|on|the|stagnant|standing|flood)\s+){1,8}water|"
     r"armed (?:person|man|woman|group|assailant|individual)\s+(?:attacks|shoots|stabs)"),
    ("HIGH", r"deep (?:pit|hole|gorge)\b[^.!?;\n]{0,40}\b(?:road|lane|route|highway)|"
     r"sparks? (?:are )?(?:coming|come|flying) (?:out of|from)|"
     r"(?:sewage|sewer) water (?:is )?(?:overflow\w*|flowing (?:into|onto))|"
     r"(?:block|blocks|blocking|blocked) (?:the )?(?:way|access|road|path) (?:for|to) (?:an? |the )?ambulances?"),
    ("MEDIUM", r"(?:pit|hole) (?:on|in) (?:the )?(?:road|street)|"
     r"(?:garbage|waste|rubbish) (?:has not been|is not|was not) (?:picked up|collected)|"
     r"(?:often|frequently) (?:block|blocks|obstruct)"),
    ("LOW", r"(?:a little|small amount of) (?:garbage|litter|trash)|(?:little|minor) paint(?: work)?"),
    ("CRITICAL", r"exposed (?:live )?(?:electric(?:al)? )?wires?|live wires?|immediate (?:danger|threat)|electrocut\w*|building collapse|armed attack|(?:toxic|poisonous) gas|"
     r"(?:cannot|can't|unable to|struggling to|can not) breathe|(?:oxygen supply|ventilators?|respirators?) (?:has |have )?(?:failed|stopped|cut off)|"
     r"(?:bridge|building|tank|wall|tower|roof)\b[^.!?;\n]{0,36}?\b(?:collapsing|collapsed|about to (?:fall|collapse))|"
     r"(?:armed|knife|gun|weapon)\b[^.!?;\n]{0,38}?\b(?:attacking|stabbing|shooting)|(?:attacking|threatening) [^.!?;\n]{0,30}with (?:a )?(?:knife|gun)"),
    ("HIGH", r"deep potholes?|major (?:road )?damage|sparking|sparks? (?:are |is )?(?:coming |flying )?from|"
     r"sewage (?:is |has )?overflow\w*|overflowing sewage|unsafe drinking water|(?:blocked|blocking) (?:an? |the )?ambulance|"
     r"ambulance (?:is )?(?:blocked|stuck)|outbreak|(?:fever|disease) (?:is )?spreading|"
     r"(?:[2-9]|\d{2,}|two|three|four|five|six|seven|eight|nine|ten) (?:days|weeks)|(?:a|one|1) week|hundreds|\d{3,} (?:people|homes|families)"),
    ("MEDIUM", r"repeated\w*|every (?:day|morning|evening|night|afternoon)|daily|again|potholes?|disruption|leak(?:age|ing)|accumulation|broken|blocked|outages?|power cuts?"),
    ("LOW", r"minor|small|routine|faded|cosmetic|maintenance|repaint\w*")
]
URGENCY_RULES = [(level,re.compile(r"\b(?:"+pattern+r")\b",re.I)) for level,pattern in URGENCY_PATTERNS]


def assess(text):
    found = []
    for label,pattern in URGENCY_RULES:
        for match in pattern.finditer(text):
            before=text[max(0,match.start()-65):match.start()]
            after=text[match.end():match.end()+45]
            if re.search(r"\b(?:no|not|without|never|no longer|no sign of|no evidence of|no reports of)\s+(?:(?:any|an?|the|visible|currently)\s+)*$",before,re.I):
                continue
            if re.match(r"\s+(?:(?:was|were|is|are|has been|have been)\s+)?(?:not (?:present|reported|found|occurring)|ruled out|repaired|fixed|resolved|removed)\b",after,re.I):
                continue
            if re.search(r"\b(?:not|never|no longer)\b",match.group(),re.I) and not match.group().lower().startswith(("can not breathe","garbage ","waste ","rubbish ")):
                continue
            if re.match(r"\s+(?:drill|simulation|exercise|prevention|training|risk assessment)\b",after,re.I):
                continue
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

def map_pin(point, public=False):
    if point is None:
        return None
    if not isinstance(point,dict) or set(point)!={"lat","lng"}:
        raise ValueError("Expected latitude and longitude.")
    for key,limit in (("lat",85.05112878),("lng",180)):
        value=point[key]
        if type(value) not in (float,int) or not -limit<=value<=limit:
            raise ValueError("Invalid map coordinates.")
    return {key:round(value,2 if public else 5) for key,value in point.items()}

def saved_route(steps,threshold):
    """Older or incomplete results must remain available for manual routing."""
    try:
        lang=steps["language"]
        rows=steps["classification"]
        if not lang["ok"] or not rows["ok"]:
            return None
        if lang["value"]["source"] not in ("eng_Latn","tam_Taml","hin_Deva","tel_Telu"):
            return None
        name=choose(rows["value"],threshold)
        return name if isinstance(name,str) else None
    except (KeyError,TypeError,IndexError,ValueError,OverflowError):
        return None

def routing_decision(steps, threshold, departments, urgency, suggestion):
    name=saved_route(steps,threshold)
    if not name:
        return None
    target=departments.get(name)
    if urgency=="CRITICAL" and suggestion and suggestion!=target:
        return None
    return target

def cosine(a,b):
    if not a or len(a)!=len(b) or not all(map(isfinite,a+b)):
        raise ValueError("Invalid vectors")
    if not any(a) or not any(b):
        raise ValueError("Zero vector")
    return sum(x*y for x,y in zip(a,b))/(sum(x*x for x in a)*sum(y*y for y in b))**.5

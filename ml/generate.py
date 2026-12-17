"""HackNorth 1.3, slides 8–9. Only fictional scenarios and locations."""
from pathlib import Path
import random,csv,datetime,itertools,collections,sys
ROOT=Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT/"backend"))
from civic.domain import DEPARTMENTS,LEVELS

# Each tuple contains two descriptions of one issue, ordered by severity.
SCENARIOS=[
 [("Minor drip from a public tap","Small leak at the drinking fountain"),("Repeated water supply disruption","Water stops every day"),("No water for 4 days","Water outage has lasted 4 days"),("Building collapse after water main burst","Water pipe burst; immediate danger from collapsing walls")],
 [("Faded cycle lane marking","Routine repaint needed for cycle path"),("Pothole beside bus stop","Broken road surface at bus stand"),("Deep pothole across traffic lane","Major damage to carriageway"),("Bridge deck failure with immediate danger","Immediate threat from collapsing bridge")],
 [("Routine maintenance for lamp paint","Minor paint damage on light pole"),("Repeated power outage","Power cuts every day"),("Sparking transformer","Sparking electrical cabinet"),("Exposed live wires","Live wire hanging over footpath")],
 [("Minor litter around bin","Small amount of waste beside bin"),("Garbage accumulation","Repeated missed waste collection"),("Sewage overflow","Sewage overflow onto pavement"),("Toxic gas from waste pit","Waste dump releasing toxic gas")],
 [("Routine clinic sign repaint","Faded clinic directions"),("Broken clinic benches","Repeated damage to clinic seats"),("Fever outbreak","Disease outbreak reported"),("Immediate danger from oxygen failure","Clinic oxygen supply failure poses immediate threat")],
 [("Faded police help sign","Routine repaint of police booth"),("Repeated obstruction of crossing","Crossing blocked by vehicles"),("Crowd blocked ambulance","Blocked ambulance at crossing"),("Armed attack in progress","Immediate threat from armed assailants")]]
TRANSLATIONS=[("Tamil","பேருந்து நிறுத்தம் அருகே சாலையில் பள்ளம் உள்ளது."),("Hindi","बस स्टॉप के पास सड़क में गड्ढा है।"),("Telugu","బస్ స్టాప్ దగ్గర రోడ్డుపై గుంత ఉంది.")]

# Unseen wording for the held-out groups. Each pair describes the same incident.
HELD_OUT = [
    [("Small drip at the pump", "A few drops escape the pump seal"),
     ("Supply stops every day at noon", "Our taps run dry each afternoon"),
     ("No piped water for 6 days", "The neighbourhood has gone nearly a week without water"),
     ("Water tower presents immediate danger", "A leaning tank is about to fall on occupied homes")],
    [("Faded arrows on the footpath", "Path arrows need a cosmetic touch-up"),
     ("Broken pavement at the bus shelter", "A pothole has formed where people board buses"),
     ("Major road damage at the junction", "Half the carriageway has washed away"),
     ("Immediate danger as flyover buckles", "Concrete is falling from the overpass onto moving cars")],
    [("Routine cleaning of a streetlamp", "Dust has collected on a lamp cover"),
     ("Power outage every evening", "The lights cut out each night"),
     ("Sparking switch box by the playground", "Sparks fly from the playground power panel"),
     ("Live wire across the school entrance", "Exposed electrical wires are touching the school gate")],
    [("Minor litter in the square", "A few wrappers remain on the plaza"),
     ("Repeated missed bin pickups", "Rubbish has accumulated since the collection truck stopped coming"),
     ("Sewage overflow near the market", "Wastewater is flooding the produce stalls"),
     ("Toxic gas escaping a drain", "People are collapsing near fumes from a manhole")],
    [("Routine replacement of a clinic poster", "A faded vaccination poster needs replacing"),
     ("Broken seats in the hospital lobby", "Hospital visitors repeatedly find damaged seating"),
     ("Outbreak of diarrhoea near school", "Hundreds of pupils report stomach illness"),
     ("Immediate threat to patients after ventilator failure", "Several patients cannot breathe because respirators stopped")],
    [("Minor scuff on a police kiosk", "Police kiosk needs cosmetic paintwork"),
     ("Cars obstruct the school crossing every day", "Repeated illegal parking blocks the school crossing"),
     ("Traffic has blocked ambulance access", "An ambulance cannot reach a patient through the crowd"),
     ("Armed attack at the station", "A person with a knife is attacking commuters")],
]
LOCAL = [
    ("Tamil", "தினமும் மதியம் குடிநீர் விநியோகம் நின்றுவிடுகிறது."),
    ("Hindi", "बस स्टैंड पर सड़क में गड्ढा हो गया है।"),
    ("Telugu", "ప్రతి సాయంత్రం విద్యుత్ సరఫరా ఆగిపోతోంది."),
    ("Tamil-English", "குப்பை வண்டி வரவில்லை. Repeated missed collections."),
    ("Hindi-English", "अस्पताल की कुर्सियाँ टूट गई हैं। Broken visitor seating."),
    ("Telugu-English", "పాఠశాల ముందు every day cars block the crossing."),
]

def write(path,rows):
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open("w",encoding="utf-8",newline="") as f:
        w=csv.DictWriter(f,fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)

def generate():
    rng=random.Random(741)
    partitions={k:[] for k in ("train","validation","test")}
    groups={}
    for index,(dep,scenarios) in enumerate(zip(DEPARTMENTS,SCENARIOS)):
        for severity,(level,scenario) in enumerate(zip(LEVELS,scenarios)):
            for split in ["train"]*3+["validation","test"]:
                a,b=HELD_OUT[index][severity] if split=="test" else scenario
                group=f"G{len(groups)+1:03}"
                area=rng.choice(["Cedar","Lake","Pine","Lotus","Willow","Coral"])
                location=f"{area} Ward {group[1:]}"
                groups[group]=[]
                for i,issue in enumerate((a,b if split=="test" else a,b)):
                    lang="English"
                    description=f"{issue} near {location}. Please arrange an inspection."
                    if split=="train":
                        pattern = (int(group[1:])-1)%5
                        if pattern==1:
                            description=f"Residents of {location} report the following problem. {issue}. Please check the site."
                        if pattern==2:
                            description=f"During a visit to {location} I noticed this issue. {issue}. Can the department investigate?"
                    if split=="validation":
                        description=f"Our neighbourhood committee in {location} requests help with this concern. {issue}."
                    if i==1 and (split=="test" or int(group[1:])%2):
                        description=f"{issue} near {location}. Please inspect the area."
                    if i==2 and split=="test":
                        issue=a
                        description=f"At {location}, residents report the following. {b}. Please send the appropriate team."
                        if level=="MEDIUM":
                            lang,issue=LOCAL[index]
                            description=issue
                    if i==2 and a.startswith("Pothole") and split=="train":
                        lang,issue=TRANSLATIONS[(int(group[1:])-1)%3]
                        description=issue
                    row=dict(id=f"{group}-{i}",title=issue,description=description,department=dep,urgency=level,language=lang,
                        submission_type=rng.choice(["text","voice","video","image","scan"]),timestamp=(datetime.datetime(2025,1,1,tzinfo=datetime.timezone.utc)+datetime.timedelta(hours=rng.randrange(6000))).isoformat(),
                        location=location,media="",group=group,user=f"SYN{rng.randrange(100):03}")
                    groups[group].append(row["id"])
                    partitions[split].append(row)
    rows=sum(partitions.values(),[])
    root=ROOT/"data"
    write(root/"raw/synthetic_petitions.csv",rows)
    for r in rows:
        r["text"]=r["title"]+"\n"+r["description"]
    write(root/"processed/processed_petitions.csv",rows)
    pairs=[]
    for name,part in partitions.items():
        rng.shuffle(part)
        write(root/f"processed/{name}.csv",part)
        ids=sorted({r["group"] for r in part})
        for j,g in enumerate(ids):
            negatives=rng.sample(groups[ids[(j+1)%len(ids)]],len(groups[g]))
            for (x,y),negative in zip(itertools.combinations(groups[g],2),negatives):
                pairs.append(dict(split=name,left=x,right=y,duplicate=1))
                pairs.append(dict(split=name,left=x,right=negative,duplicate=0))
    write(root/"processed/duplicate_pairs.csv",pairs)
    for k in ("language","department","urgency"):
        print(k,collections.Counter(r[k] for r in rows))
    print("Pairs",len(pairs))

if __name__=="__main__":
    from validate import validate
    generate()
    validate()

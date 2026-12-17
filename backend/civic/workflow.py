import os,time
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from .models import *
from .domain import NEXT, choose, cosine, assess, language
from . import adapters

def visible(user):
    qs = Petition.objects.exclude(status="DRAFT")
    if user.role=="admin":
        return qs
    if user.role=="officer":
        return qs.filter(department__in=user.officer.departments.all())
    return Petition.objects.filter(owner=user)

def public():
    return Petition.objects.filter(visibility="PUBLIC",hidden=False,submitted__isnull=False)

def notify(p,event,message,staff=False):
    ids = {p.owner_id}
    if staff:
        staff_users = User.objects.filter(is_active=True)
        if p.department_id:
            staff_users = staff_users.filter(officer__departments=p.department)
        else:
            staff_users = staff_users.filter(is_superuser=True)
        ids.update(staff_users.values_list("pk",flat=True))
    if p.visibility=="PUBLIC" and not p.hidden:
        ids.update(p.communityinteraction_set.values_list("user_id",flat=True))
    for uid in ids:
        Notification.objects.get_or_create(petition=p,recipient_id=uid,event=event,defaults={"message":message})

def record(p,actor,status,remarks="",action="Status",internal=False):
    old = p.status
    rerouted=action in ('Transfer','Reject Route') and status=='UNDER_REVIEW' and old in ('ASSIGNED','IN_PROGRESS','AWAITING_INFORMATION')
    if old!=status and not rerouted and status not in NEXT.get(old,[]):
        raise ValidationError("Invalid status transition.")
    if not internal and (not actor or actor.role=="citizen") and status!="SUBMITTED" and action!="Citizen response":
        raise PermissionDenied()
    if status in ("RESOLVED","REJECTED","AWAITING_INFORMATION") and not remarks:
        raise ValidationError("Please include official remarks.")
    p.status=status
    p.version+=1
    p.save()
    h=PetitionStatusHistory.objects.create(petition=p,actor=actor,previous=old,status=status,remarks=remarks)
    AuditLog.objects.create(actor=actor,petition=p,action=f"{action} {old} to {status} department {p.department_id} officer {p.assignee_id} priority {p.urgency}")
    notify(p,str(h.pk),action+" · "+status,True)

def settings_row():
    return ModelSettings.objects.get_or_create(pk=1,defaults=dict(
        route_threshold=float(os.getenv("ROUTE_THRESHOLD",".75")),
        match_threshold=float(os.getenv("MATCH_THRESHOLD",".84"))))[0]

def duplicates(p,text,threshold):
    vector=adapters.embed(text)
    model=os.environ["E5_PATH"]
    cosine(vector,vector)
    PetitionEmbedding.objects.update_or_create(petition=p,defaults=dict(vector=vector,model=model))
    scores=[]
    for item in PetitionEmbedding.objects.filter(model=model).exclude(petition=p).iterator():
        score=cosine(vector,item.vector)
        if score>=threshold:
            scores.append((score,item.petition_id))
    for score,other in sorted(scores,reverse=True)[:10]:
        DuplicateMatch.objects.update_or_create(petition=p,other_id=other,defaults=dict(score=score))
    return "Search complete"

def process(job):
    p=job.petition
    cfg=settings_row()
    steps=job.steps
    def stage(name,fn,model=False):
        if steps.get(name,{}).get("ok"):
            return steps[name]["value"]
        start=time.monotonic()
        try:
            if model and not cfg.enabled:
                raise RuntimeError()
            value=fn()
            result=dict(ok=True,value=value)
        except Exception:
            value=None
            result=dict(ok=False,error="Unavailable or uncertain. Manual review required.")
        result["ms"]=round(1000*(time.monotonic()-start),2)
        steps[name]=result
        job.save(update_fields=["steps","updated"])
        AuditLog.objects.create(petition=p,action=f"Stage {name} {'completed' if result['ok'] else 'unavailable'}")
        return value

    raw=p.title+"\n"+p.description
    stage("intake",lambda:dict(language=language(raw),formats=list(p.petitionmedia_set.values_list("kind",flat=True))))
    norm=stage("language",lambda:adapters.normalize(raw),True)
    text=norm["text"] if norm else raw
    def classify():
        if not norm:
            raise ValueError()
        rows=adapters.classify(text)
        PetitionClassification.objects.update_or_create(petition=p,defaults={"predictions":rows})
        return rows
    rows=stage("classification",classify,True)
    def severity():
        result=assess(text)
        UrgencyAssessment.objects.update_or_create(petition=p,defaults=dict(assessment=result))
        return result
    if norm and steps.get("urgency",{}).get("source")=="original":
        steps.pop("urgency")
    urgency=stage("urgency",severity)
    steps["urgency"]["source"]="normalized" if norm else "original"
    stage("duplicates",lambda:duplicates(p,raw,cfg.match_threshold),True)
    def summary():
        if p.visibility=="PRIVATE" and os.getenv("ALLOW_PRIVATE_AI")!="1":
            raise PermissionError()
        return adapters.summarize(text)
    stage("summary",summary,True)
    with transaction.atomic():
        p=Petition.objects.select_for_update().get(pk=p.pk)
        name=choose(rows,cfg.route_threshold) if norm and norm["source"]!="mixed" else None
        candidate=Department.objects.filter(name=name,active=True,officerprofile__user__is_active=True).first() if name else None
        steps["routing"]=dict(ok=True,value=candidate.name if candidate else "Administrator review")
        job.state="COMPLETE" if all(x["ok"] for x in steps.values()) else "NEEDS_REVIEW"
        job.save()
        if p.status=="PROCESSING":
            p.urgency=urgency["level"] if urgency else "UNKNOWN"
            p.department=candidate
            record(p,None,"UNDER_REVIEW",action="Triage finished",internal=True)
        else:
            notify(p,"retry-"+str(job.attempts),"Triage retry complete",True)

def run_one():
    stale=timezone.now()-timedelta(minutes=20)
    with transaction.atomic():
        job=AIProcessingJob.objects.select_for_update(skip_locked=True).filter(
            Q(state="QUEUED")|Q(state="RUNNING",updated__lt=stale)).order_by("created").first()
        if not job:
            return False
        job.state="RUNNING"
        job.attempts+=1
        job.save()
        p=Petition.objects.select_for_update().get(pk=job.petition_id)
        if p.status=="SUBMITTED":
            record(p,None,"PROCESSING",internal=True)
    try:
        process(job)
    except Exception:
        with transaction.atomic():
            job.state="FAILED"
            job.save(update_fields=["state","updated"])
            p=Petition.objects.select_for_update().get(pk=job.petition_id)
            if p.status=="PROCESSING":
                record(p,None,"UNDER_REVIEW",action="Manual review required",internal=True)
            AuditLog.objects.create(petition=p,action="Worker failure")
    return True

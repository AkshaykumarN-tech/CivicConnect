import os,time
from datetime import timedelta
from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import ValidationError, PermissionDenied
from .models import *
from .domain import NEXT, routing_decision, cosine, assess, language
from . import adapters, gemini
from .domain import CONTACT
from .issues import issue_parts, issue_scores, qualified, ROAD, DRAIN
from .location_v1 import same_location

def visible(user):
    qs = Petition.objects.exclude(status="DRAFT")
    if user.role=="admin":
        return qs
    if user.role=="officer":
        departments=user.officer.departments.all()
        shared=DepartmentTask.objects.filter(department__in=departments).exclude(status__in=DepartmentTask.REVIEW_STATES)
        return qs.filter(Q(department__in=departments)|Q(pk__in=shared.values("petition_id")))
    return Petition.objects.filter(owner=user)

def public():
    return Petition.objects.filter(visibility="PUBLIC",hidden=False,submitted__isnull=False)

def inbox_for(user):
    allowed=visible(user)
    if user.role=="citizen":
        allowed=allowed|public()
    rows=Notification.objects.filter(
        Q(petition=None)|Q(petition__in=allowed),recipient=user
    )
    if not user.is_superuser:
        rows=rows.exclude(Q(event__startswith="application-") | Q(event__startswith="decision-") |
                          Q(event="officer-access"))
    return rows.order_by("-created","-pk")

def notify(p,event,message,staff=False,assigned=False):
    ids = {p.owner_id}
    if staff:
        staff_users = User.objects.filter(is_active=True)
        if p.department_id:
            targets=set(p.departmenttask_set.exclude(status__in=DepartmentTask.REVIEW_STATES).values_list("department_id",flat=True))
            targets.add(p.department_id)
            staff_users = staff_users.filter(officer__departments__in=targets)
            if p.status=="UNDER_REVIEW" and (p.urgency=="CRITICAL" or staff_users.values("officer__departments").distinct().count()<len(targets)):
                ids.update(User.objects.filter(is_superuser=True,is_active=True).values_list("pk",flat=True))
        else:
            staff_users = staff_users.filter(is_superuser=True)
        ids.update(staff_users.values_list("pk",flat=True))
    if p.visibility=="PUBLIC" and not p.hidden:
        ids.update(p.communityinteraction_set.values_list("user_id",flat=True))
    for uid in ids:
        text="Assigned to you" if assigned and uid==p.assignee_id else message
        Notification.objects.get_or_create(petition=p,recipient_id=uid,event=event,defaults={"message":text})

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
    updates={
        "Assign":"An officer was assigned",
        "Transfer":"Petition routed to another department",
        "Automatic routing":"Petition routed to the department",
        "Citizen response":"The citizen provided more information",
        "Remark":"An officer added a remark",
        "Priority":"Priority updated",
    }
    message=updates.get(action,action)+" · "+status
    notify(p,str(h.pk),message,True,assigned=action=="Assign")

def settings_row():
    return ModelSettings.objects.get_or_create(pk=1,defaults=dict(
        route_threshold=float(os.getenv("ROUTE_THRESHOLD",".75")),
        match_threshold=float(os.getenv("MATCH_THRESHOLD",".84"))))[0]

def duplicates(p,text,threshold):
    if not p.location.strip() and p.pin is None:
        return "No location supplied. Duplicate suggestions skipped."
    vector=adapters.embed(text)
    model=os.environ["E5_PATH"]
    cosine(vector,vector)
    PetitionEmbedding.objects.update_or_create(petition=p,defaults=dict(vector=vector,model=model))
    # Jobs can finish out of order. Keep the earlier report as the reference
    # even if its embedding only became available on a later retry.
    scores=[]
    embeddings=PetitionEmbedding.objects.filter(model=model,petition__submitted__isnull=False).exclude(petition=p)
    rows=embeddings.values_list("petition_id","petition__submitted","vector","petition__location","petition__pin")
    for other,submitted,values,area,pin in rows.iterator():
        if not same_location(p.location,p.pin,area,pin):
            continue
        score=cosine(vector,values)
        if score<threshold:
            continue
        if (submitted,other)<(p.submitted,p.pk):
            scores.append((score,other))
        else:
            save_candidate(other,p.pk,score)
    for score,other in sorted(scores,reverse=True)[:10]:
        save_candidate(p.pk,other,score)
    return "Search complete"

@transaction.atomic
def save_candidate(newer,earlier,score):
    # Preserve adjudicated matches when a late candidate changes the ranking.
    matches=DuplicateMatch.objects.filter(petition_id=newer,location_match=True)
    if matches.filter(other_id=earlier).exists():
        return
    if matches.count()>=10:
        weakest=matches.select_for_update().filter(confirmed=None).order_by("score","pk").first()
        if not weakest or weakest.score>=score:
            return
        weakest.delete()
    DuplicateMatch.objects.create(petition_id=newer,other_id=earlier,score=score,location_match=True)


def route_issues(p,steps,cfg,departments):
    scores=qualified(steps["issues"].get("value",[]),cfg.route_threshold)
    selected={departments[k]:score for k,score in scores.items() if k in departments}
    if p.urgency=="CRITICAL" and p.suggestion_id and p.suggestion_id not in selected:
        selected={}
    if selected:
        p.department_id=next(iter(selected))
        # An uncertain issue is visible to administrators without
        # giving the proposed department access to the report.
        known=dict(Department.objects.values_list("name","pk"))
        for item in steps["issues"]["value"]:
            dep=known.get(item["subject"])
            if dep and dep not in selected:
                DepartmentTask.objects.create(petition=p,department_id=dep,status="PENDING_REVIEW")
                AuditLog.objects.create(petition=p,action=f"Issue held for review department {dep}")
        if p.departmenttask_set.filter(status="PENDING_REVIEW").exists():
            for admin in User.objects.filter(is_superuser=True,is_active=True):
                Notification.objects.get_or_create(petition=p,recipient=admin,event="partial-route",
                    defaults={"message":"An additional issue needs routing review."})
        for dep,score in selected.items():
            DepartmentTask.objects.create(petition=p,department_id=dep,score=score)
            AuditLog.objects.create(petition=p,action=f"Automatic issue routing department {dep} score {score:.4f}")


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
                raise adapters.StageNotice("Model processing is disabled by an administrator.")
            value=fn()
            result=dict(ok=True,value=value)
        except adapters.StageNotice as notice:
            value=None
            result=dict(ok=False,error=str(notice),retryable=False)
        except gemini.ServiceError as error:
            value=None
            result=dict(ok=False,error=str(error),retryable=True)
        except Exception:
            value=None
            messages={
                "classification":"Department prediction failed. Review the routing manually.",
                "language":"Language or translation uncertain. Check the original wording.",
                "duplicates":"Similarity search failed. No duplicate assessment is available.",
                "summary":"Summary request failed. Check the original text or retry.",
            }
            result=dict(ok=False,error=messages.get(name,"Unavailable or uncertain. Manual review required."),retryable=True)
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
            raise adapters.StageNotice("Classification requires a successful language check.")
        rows=adapters.classify(text)
        PetitionClassification.objects.update_or_create(petition=p,defaults={"predictions":rows})
        return rows
    stage("classification",classify,True)
    if norm and norm["source"]!="mixed" and issue_parts(text):
        stage("issues",lambda:issue_scores(text,lambda part:adapters.classify(part,issue=True)),True)
        if steps["issues"]["ok"]:
            steps["issues"]["road_checked"]=True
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
        if p.visibility!="PUBLIC" and not gemini.settings()[3]:
            raise adapters.StageNotice("Private petition. External summaries are disabled for private text.")
        if p.hidden or CONTACT.search(raw):
            raise adapters.StageNotice("Hidden or potentially sensitive report. Review locally.")
        return adapters.summarize(text)
    stage("summary",summary,True)
    with transaction.atomic():
        p=Petition.objects.select_for_update().get(pk=p.pk)
        initial=p.status=="PROCESSING"
        if initial:
            p.urgency=urgency["level"] if urgency else "UNKNOWN"
        routed=False
        if (cfg.enabled and not p.hidden and (initial or p.status=="UNDER_REVIEW")
                and not p.department_id and not p.assignee_id and not p.petitionassignment_set.exists()):
            departments=dict(Department.objects.filter(active=True).values_list("name","pk"))
            if "issues" in steps:
                route_issues(p,steps,cfg,departments)
            else:
                p.department_id=routing_decision(steps,cfg.route_threshold,departments,p.urgency,p.suggestion_id)
            routed=bool(p.department_id)
        steps["routing"]=dict(ok=True,value=p.department.name if p.department_id else "Administrator review")
        job.state="COMPLETE" if p.department_id and not p.departmenttask_set.filter(status__in=DepartmentTask.REVIEW_STATES).exists() and all(x["ok"] for x in steps.values()) else "NEEDS_REVIEW"
        job.save()
        if initial or routed:
            record(p,None,"UNDER_REVIEW",action="Automatic routing" if routed else "Triage finished",internal=True)
        else:
            notify(p,"retry-"+str(job.attempts),"Triage retry complete",True)

def recover_unstaffed_routes():
    """Recheck legacy cases without overriding a staff decision."""
    cfg=settings_row()
    if not cfg.enabled:
        return 0
    departments=dict(Department.objects.filter(active=True).values_list("name","pk"))
    eligible=Petition.objects.filter(status="UNDER_REVIEW",assignee=None,
        petitionassignment__isnull=True,hidden=False).filter(
            Q(department=None,departmenttask__isnull=True) |
            Q(department__name__in=[DRAIN,"Water Supply"],departmenttask__isnull=True) |
            Q(departmenttask__department__name=ROAD,departmenttask__status="PENDING_REVIEW"))
    jobs=AIProcessingJob.objects.filter(petition__in=eligible,state__in=["COMPLETE","NEEDS_REVIEW"])
    count=0
    for job in jobs.select_related("petition").iterator():
        language_step=job.steps.get("language",{})
        norm=language_step.get("value") or {}
        text=norm.get("text","")
        parts=issue_parts(text) if language_step.get("ok") and norm.get("source") in (
            "eng_Latn","tam_Taml","hin_Deva","tel_Telu") else {}
        previous=job.steps.get("issues",{})
        if job.petition.department_id and (previous.get("road_checked") or not (ROAD in parts and DRAIN in parts)):
            continue
        if ROAD in parts and DRAIN in parts and not previous.get("road_checked"):
            try:
                scores=issue_scores(text,lambda part:adapters.classify(part,issue=True))
            except Exception:
                # Keep the job available for retry when local models are offline.
                continue
        elif previous.get("ok") and parts and not job.petition.department_id:
            scores=previous.get("value",[])
        elif "issues" in job.steps or parts:
            continue
        else:
            scores=None
        if scores is not None:
            with transaction.atomic():
                locked=AIProcessingJob.objects.select_for_update().filter(pk=job.pk,updated=job.updated).first()
                if not locked:
                    continue
                p=Petition.objects.select_for_update().get(pk=job.petition_id)
                if not eligible.filter(pk=p.pk).exists() or p.department_id!=job.petition.department_id:
                    continue
                current=settings_row()
                if not current.enabled:
                    continue
                active=dict(Department.objects.filter(active=True).values_list("name","pk"))
                changed=scores!=previous.get("value") or not previous.get("road_checked")
                if changed:
                    locked.steps["issues"]=dict(ok=True,value=scores,road_checked=True)
                if p.department_id:
                    # Extend an untouched automatic route only if Roads independently qualifies.
                    road_id=active.get(ROAD)
                    score=qualified(scores,current.route_threshold).get(ROAD)
                    if (not score or not road_id or p.urgency=="CRITICAL"
                            or p.petitionstatushistory_set.filter(actor__isnull=False).exclude(status="SUBMITTED").exists()
                            or not AuditLog.objects.filter(petition=p,actor=None,
                                action__startswith="Automatic routing ").exists()):
                        locked.save(update_fields=["steps","updated"])
                        continue
                    DepartmentTask.objects.get_or_create(petition=p,department_id=p.department_id)
                    DepartmentTask.objects.update_or_create(petition=p,department_id=road_id,
                        defaults={"status":"UNDER_REVIEW","score":score})
                    AuditLog.objects.create(petition=p,action=f"Recovered Roads issue score {score:.4f}")
                else:
                    route_issues(p,locked.steps,current,active)
                if p.department_id:
                    locked.steps["routing"]=dict(ok=True,value=p.department.name)
                    locked.state="NEEDS_REVIEW" if (p.departmenttask_set.filter(
                        status__in=DepartmentTask.REVIEW_STATES).exists() or
                        not all(step.get("ok") for step in locked.steps.values())) else "COMPLETE"
                    record(p,None,p.status,action="Automatic routing",internal=True)
                    count+=1
                if changed or p.department_id:
                    locked.save(update_fields=["steps","state","updated"])
            continue
        target=routing_decision(job.steps,cfg.route_threshold,departments,job.petition.urgency,job.petition.suggestion_id)
        if not target:
            continue
        with transaction.atomic():
            locked=AIProcessingJob.objects.select_for_update().filter(pk=job.pk,updated=job.updated).first()
            if not locked:
                continue
            p=Petition.objects.select_for_update().get(pk=job.petition_id)
            if not eligible.filter(pk=p.pk).exists():
                continue
            if target!=routing_decision(locked.steps,cfg.route_threshold,departments,p.urgency,p.suggestion_id):
                continue
            p.department_id=target
            locked.steps["routing"]=dict(ok=True,value=p.department.name)
            if all(step.get("ok") for step in locked.steps.values()):
                locked.state="COMPLETE"
            locked.save(update_fields=["steps","state","updated"])
            record(p,None,p.status,action="Automatic routing",internal=True)
            count+=1
    return count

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

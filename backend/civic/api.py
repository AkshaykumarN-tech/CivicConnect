import os,re
from django.db import transaction
from django.db.models import Count,Exists,OuterRef,Prefetch,Q
from django.db.models.functions import Coalesce
from django.http import HttpResponse
from django.shortcuts import get_object_or_404
from django.utils import timezone
from rest_framework import viewsets,serializers
from rest_framework.decorators import action
from rest_framework.exceptions import ValidationError,PermissionDenied,APIException
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle, UserRateThrottle
from .accounts import Citizen,Staff
from .models import *
from .domain import LEVELS,CONTACT,NEXT,map_pin
from .workflow import visible,public,record
from . import media

class Conflict(APIException):
    status_code=409
    default_detail="This petition changed. Refresh and try again."

class Draft(serializers.ModelSerializer):
    id=serializers.UUIDField()
    visibility=serializers.ChoiceField(choices=["PUBLIC","PRIVATE"])
    description=serializers.CharField(max_length=8000,allow_blank=True)
    suggestion=serializers.PrimaryKeyRelatedField(queryset=Department.objects.filter(active=True),allow_null=True,required=False)
    class Meta:
        model=Petition
        fields=["id","title","description","location","pin","share_pin","share_location","share_images","visibility","suggestion"]
    def validate(self,d):
        try:
            d["pin"]=map_pin(d.get("pin"))
        except ValueError as exc:
            raise ValidationError(str(exc))
        d["share_pin"]=bool(d["pin"] and d["visibility"]=="PUBLIC" and d.get("share_pin"))
        loc=d.get("location","")
        if loc and (not any(c.isalpha() for c in loc) or CONTACT.search(loc)):
            raise ValidationError("Use an approximate area name.")
        if d["visibility"]=="PUBLIC" and CONTACT.search(d["title"]+" "+d["description"]):
            raise ValidationError("Remove personal contact details before posting publicly.")
        return d

def item(m,own=False):
    return dict(id=m.pk,kind=m.kind,mime=m.mime,state=m.state,extracted=m.extracted if own else "")

def render(p,u,feed=False,detail=False):
    data=dict(id=p.id,ref=p.ref,title=p.title,description=p.description,status=p.status,urgency=p.urgency,
        department=p.department.name if p.department else None,visibility=p.visibility,submitted=p.submitted,
        pin=(map_pin(p.pin,public=True) if p.share_pin and p.visibility=="PUBLIC" else None) if feed else p.pin,
        location=p.location if not feed or p.share_location else "",created=p.created)
    tasks=list(p.departmenttask_set.all())
    data["departments"]=[t.department.name for t in tasks if t.status not in DepartmentTask.REVIEW_STATES] if tasks else ([data["department"]] if p.department_id else [])
    if feed:
        comments=p.communitycomment_set.filter(hidden=False)
        media_rows=p.petitionmedia_set.filter(kind__in=["image","video"]) if detail else p.shared_media
        data.update(alias=p.owner.citizenprofile.alias,
            supports=p.communityinteraction_set.count() if detail else p.support_count,
            supported=p.communityinteraction_set.filter(user=u).exists() if detail else p.has_supported,
            comment_count=comments.count() if detail else p.visible_comments,
            media=[item(m) for m in media_rows] if p.share_images else [])
        if detail:
            data["comments"]=[dict(id=c.id,alias=c.author.citizenprofile.alias,body=c.body,mine=c.author_id==u.pk,created=c.created) for c in comments.select_related("author__citizenprofile").order_by("created")]
        return data
    job=getattr(p,"aiprocessingjob",None)
    data.update(version=p.version,assignee=p.assignee_id,processing=job.state if job else None,suggestion=p.suggestion_id,
        duplicate=(p.duplicatematch_set.filter(location_match=True,other__in=visible(u)).exclude(confirmed=False).exists() if detail
                   else p.has_duplicate) if u.role!="citizen" else False)
    if tasks:
        data["assigned_to_me"]=any(t.officer_id==u.pk and t.status not in DepartmentTask.REVIEW_STATES for t in tasks)
        if detail:
            owned=set(u.officer.departments.values_list("pk",flat=True)) if u.role=="officer" else set()
            data["tasks"]=[dict(id=t.pk,department=t.department.name,status=t.status,
                **(dict(score=t.score,mine=t.department_id in owned,assigned=t.officer_id==u.pk)
                    if u.role!="citizen" else {})) for t in tasks]
    if detail:
        data.update(media=[item(m,True) for m in p.petitionmedia_set.all()],share_images=p.share_images,share_location=p.share_location,share_pin=p.share_pin,
            feedback=p.feedback,rating=p.rating,history=list(p.petitionstatushistory_set.order_by("pk").values("previous","status","remarks","created")))
        if u.role!="citizen":
            steps=dict(job.steps) if job else {}
            if "routing" in steps:
                steps["routing"]=dict(ok=True,value=", ".join(data["departments"]) or "Administrator review")
            data.update(steps=steps,next=NEXT.get(p.status,[]) if p.status not in ("SUBMITTED","PROCESSING") else [],
                matches=[dict(id=d.pk,ref=d.other.ref,other=d.other_id,score=d.score,confirmed=d.confirmed,status=d.other.status)
                    for d in p.duplicatematch_set.filter(location_match=True,other__in=visible(u)).select_related("other")],
                officers=[] if tasks else list(User.objects.filter(officer__departments=p.department,is_active=True,officer__isnull=False).values("id","username")) if p.department else [])
    return data

def filtered(q,r):
    params=r.query_params
    term=params.get("q","")[:160]
    if term:
        q=q.filter(Q(title__icontains=term)|Q(description__icontains=term)|Q(ref__icontains=term))
    for name in ["department","urgency","status"]:
        if params.get(name):
            if name=="department":
                shared=DepartmentTask.objects.filter(department__name=params[name]).exclude(status__in=DepartmentTask.REVIEW_STATES)
                q=q.filter(Q(department__name=params[name])|Q(pk__in=shared.values("petition_id")))
            else:
                q=q.filter(**{name:params[name]})
    if params.get("location"):
        q=q.filter(share_location=True,location__icontains=params["location"])
    if params.get("sort")=="popular":
        return q.annotate(n=Count("communityinteraction")).order_by("-n","-created")
    return q.order_by("-created")

class PetitionViewSet(viewsets.ViewSet):
    lookup_value_regex="[0-9a-fA-F-]{36}"
    throttle_classes=[UserRateThrottle,ScopedRateThrottle]
    def get_throttles(self):
        self.throttle_scope="write" if self.request.method=="POST" else None
        return super().get_throttles()

class Cases(PetitionViewSet):
    def list(self,r):
        allowed=visible(r.user)
        rows=filtered(allowed,r).prefetch_related("departmenttask_set__department").select_related("department","aiprocessingjob")
        if r.user.role!="citizen":
            rows=rows.annotate(has_duplicate=Exists(DuplicateMatch.objects.filter(
                petition_id=OuterRef("pk"),location_match=True,other__in=allowed).exclude(confirmed=False)))
        return Response([render(p,r.user) for p in rows])

    def retrieve(self,r,pk=None):
        return Response(render(get_object_or_404(visible(r.user),pk=pk),r.user,detail=True))

    @transaction.atomic
    def create(self,r):
        if r.user.role!="citizen":
            raise PermissionDenied()
        s=Draft(data=r.data)
        s.is_valid(raise_exception=True)
        values=s.validated_data
        CitizenProfile.objects.get_or_create(user=r.user)
        p,created=Petition.objects.get_or_create(pk=values.pop("id"),defaults=dict(owner=r.user,**values))
        if p.owner!=r.user:
            raise Conflict()
        if not created and p.status!="DRAFT" and values["visibility"]!=p.visibility:
            raise Conflict()
        if not created and p.status=="DRAFT":
            p=locked(r, p.id)
            if p.status!="DRAFT":
                raise Conflict()
            for key,value in values.items():
                setattr(p,key,value)
            p.version+=1
            p.save()
        return Response(render(p,r.user,detail=True),201 if created else 200)

    @action(detail=True,methods=["post"],permission_classes=[Citizen])
    @transaction.atomic
    def upload(self,r,pk=None):
        p=get_object_or_404(visible(r.user).select_for_update(),pk=pk,status="DRAFT")
        files=r.FILES.getlist("files")
        if not files or len(files)+p.petitionmedia_set.count()>int(os.getenv("MAX_FILES","5")):
            raise ValidationError("Check the attachment count.")
        items=[media.validate(f) for f in files]
        digests={x[-1] for x in items}
        if len(digests)!=len(items) or p.petitionmedia_set.filter(digest__in=digests).exists():
            raise ValidationError("Duplicate attachment.")
        for entry in items:
            media.save(p,entry)
        p.version+=1
        p.save()
        return Response(render(p,r.user,detail=True),201)

    @action(detail=True,methods=["post"],permission_classes=[Citizen])
    @transaction.atomic
    def evidence(self,r,pk=None):
        p=get_object_or_404(visible(r.user).select_for_update(),pk=pk,status="DRAFT")
        m=get_object_or_404(p.petitionmedia_set,pk=r.data.get("id"))
        if r.data.get("retry") and m.state=="FAILED":
            m.state="QUEUED"
            m.save()
        elif r.data.get("remove") is True:
            m.delete()
            transaction.on_commit(lambda:media.discard(m),robust=True)
        else:
            raise ValidationError("Invalid evidence change.")
        p.version+=1
        p.save()
        return Response(render(p,r.user,detail=True))

    @action(detail=True,methods=["post"],permission_classes=[Citizen])
    @transaction.atomic
    def submit(self,r,pk=None):
        p=get_object_or_404(visible(r.user).select_for_update(),pk=pk)
        if p.status=="DRAFT":
            if p.version!=r.data.get("version"):
                raise Conflict()
            if not p.description.strip() or (p.petitionmedia_set.exists() and r.data.get("confirmed") is not True):
                raise ValidationError("Enter and confirm the final petition text.")
            p.submitted=timezone.now()
            record(p,r.user,"SUBMITTED",action="Petition received")
            AIProcessingJob.objects.create(petition=p)
        return Response(render(p,r.user,detail=True))

    @action(detail=True,methods=["post"],permission_classes=[Citizen])
    @transaction.atomic
    def respond(self,r,pk=None):
        p=locked(r,pk)
        message=body(r)
        if p.status=="AWAITING_INFORMATION":
            record(p,r.user,"IN_PROGRESS",message,"Citizen response")
        elif p.status in ("RESOLVED","CLOSED") and not p.feedback:
            if r.data.get("rating") is not None:
                p.rating=serializers.IntegerField(min_value=1,max_value=5).run_validation(r.data["rating"])
            p.feedback=message
            p.version+=1
            p.save()
        else:
            raise Conflict()
        return Response(render(p,r.user,detail=True))

    @action(detail=True,methods=["post"],permission_classes=[Staff])
    @transaction.atomic
    def review(self,r,pk=None):
        p=locked(r,pk)
        if p.status in ("SUBMITTED","PROCESSING"):
            raise Conflict()
        op=r.data.get("op")
        if op=="transfer" and not r.user.is_superuser:
            raise PermissionDenied("Only administrators can change the department.")
        remarks=body(r,required=op in ("priority","transfer","remark","reject_route"))
        status=p.status
        if op=="retry":
            job=p.aiprocessingjob
            if job.state not in ("NEEDS_REVIEW","FAILED"):
                raise Conflict()
            job.state="QUEUED"
            job.save()
            AuditLog.objects.create(actor=r.user,petition=p,action="Retry requested")
            return Response({"queued":True})
        if op=="duplicate":
            d=get_object_or_404(p.duplicatematch_set.filter(location_match=True,other__in=visible(r.user)),pk=r.data.get("match"))
            if type(r.data.get("confirmed"))!=bool:
                raise ValidationError()
            d.confirmed=r.data["confirmed"]
            d.save()
            AuditLog.objects.create(actor=r.user,petition=p,action=f"Duplicate {d.pk} {d.confirmed}")
            return Response({"saved":True})
        if status in ("REJECTED","CLOSED"):
            raise Conflict()
        shared=p.departmenttask_set.exists()
        if op=="task":
            if not shared or status=="RESOLVED":
                raise Conflict()
            return task_action(p,r,remarks)
        if shared and (op in ("transfer","reject_route","assign") or (op=="status" and status!="RESOLVED")):
            raise ValidationError("Update each department separately.")
        if op in ("transfer","reject_route","assign"):
            if status=="RESOLVED":
                raise Conflict()
            if op=="assign":
                if not p.department or p.status not in ("UNDER_REVIEW","ASSIGNED","IN_PROGRESS","AWAITING_INFORMATION"):
                    raise Conflict()
                p.assignee=get_object_or_404(User,pk=r.data.get("officer"),is_active=True,officer__departments=p.department)
                if status=="UNDER_REVIEW":
                    status="ASSIGNED"
            else:
                if op=="reject_route":
                    if not p.department_id:
                        raise Conflict()
                    p.department=None
                else:
                    target=get_object_or_404(Department,pk=r.data.get("department"),active=True)
                    if target.pk==p.department_id:
                        raise ValidationError("Choose a different department.")
                    p.department=target
                p.assignee=None
                status="UNDER_REVIEW"
            PetitionAssignment.objects.create(petition=p,department=p.department,officer=p.assignee,by=r.user)
        elif op=="priority":
            if r.data.get("urgency") not in LEVELS:
                raise ValidationError()
            p.urgency=r.data["urgency"]
        elif op=="status":
            status=r.data.get("status")
            if status=="ASSIGNED" or status not in NEXT.get(p.status,[]) or (not p.assignee and status!="REJECTED"):
                raise Conflict()
        elif op!="remark":
            raise ValidationError()
        record(p,r.user,status,remarks,action=op.replace("_"," ").title())
        return Response({"saved":True})

def task_action(p,r,remarks):
    # The parent row is locked and version checked by review().
    task=get_object_or_404(p.departmenttask_set,pk=r.data.get("task"))
    action=r.data.get("action")
    name=task.department.name
    if action=="dismiss":
        if not r.user.is_superuser:
            raise PermissionDenied()
        if task.status not in DepartmentTask.REVIEW_STATES or not remarks or not p.departmenttask_set.exclude(pk=task.pk).exists():
            raise ValidationError("Only a review item can be dismissed. Include a reason and retain at least one task.")
        task.status="DISMISSED"
    elif action=="redirect":
        if not r.user.is_superuser:
            raise PermissionDenied()
        if task.status not in DepartmentTask.REVIEW_STATES or not remarks:
            raise ValidationError("A returned task and a reason are required.")
        dep=get_object_or_404(Department,pk=r.data.get("department"),active=True)
        if p.departmenttask_set.exclude(pk=task.pk).filter(department=dep).exists():
            raise ValidationError("That department already has a task.")
        task.department=dep
        task.status="UNDER_REVIEW"
        task.score=None
        name=f"{name} to {dep.name}"
    else:
        if r.user.role!="officer" or not r.user.officer.departments.filter(pk=task.department_id,active=True).exists():
            raise PermissionDenied()
        if action=="accept" and task.status=="UNDER_REVIEW":
            task.officer=r.user
            task.status="ASSIGNED"
        elif action=="return" and task.status in ("UNDER_REVIEW","ASSIGNED","IN_PROGRESS"):
            if task.officer_id and task.officer_id!=r.user.pk:
                raise PermissionDenied()
            if not remarks:
                raise ValidationError("Explain why this task needs review.")
            task.status="RETURNED"
            task.officer=None
        elif task.officer_id==r.user.pk and action=="start" and task.status=="ASSIGNED":
            task.status="IN_PROGRESS"
        elif task.officer_id==r.user.pk and action=="resolve" and task.status=="IN_PROGRESS":
            if not remarks:
                raise ValidationError("Describe the completed work.")
            task.status="RESOLVED"
        else:
            raise Conflict()
    task_id=task.pk
    if action=="dismiss":
        task.delete()
    else:
        task.save()
    tasks=list(p.departmenttask_set.order_by("pk"))
    active=[t for t in tasks if t.status not in DepartmentTask.REVIEW_STATES]
    p.department_id=active[0].department_id if active else None
    p.assignee_id=next((t.officer_id for t in active if t.officer_id and t.status!="RESOLVED"),None)
    status=p.status
    if all(t.status=="RESOLVED" for t in tasks):
        status="RESOLVED"
        p.assignee_id=task.officer_id or tasks[0].officer_id
    elif action=="accept" and status=="UNDER_REVIEW":
        status="ASSIGNED"
    elif action=="start" and status=="ASSIGNED":
        status="IN_PROGRESS"
    if action in ("accept","return","redirect"):
        PetitionAssignment.objects.create(petition=p,department=task.department,officer=task.officer,by=r.user)
    note=f"{name} - {task.status.replace('_',' ').title()}"
    record(p,r.user,status,note+(" - "+remarks if remarks else ""),action="Department task")
    AuditLog.objects.create(petition=p,actor=r.user,action=f"Task {task_id} department {task.department_id} {action}")
    if action=="return":
        for admin in User.objects.filter(is_active=True,is_superuser=True):
            Notification.objects.create(petition=p,recipient=admin,event=f"returned-{task.pk}-{p.version}",
                                        message="Department task requires review")
    return Response({"saved":True})

def locked(r,pk):
    p=get_object_or_404(visible(r.user).select_for_update(),pk=pk)
    if p.version!=r.data.get("version"):
        raise Conflict()
    return p

def body(r,required=True):
    return serializers.CharField(max_length=600,allow_blank=not required).run_validation(r.data.get("body",""))

class Feed(PetitionViewSet):
    permission_classes=[Citizen]
    def list(self,r):
        # Keep comments separate so multiple comments cannot inflate support totals.
        comments=CommunityComment.objects.filter(petition_id=OuterRef("pk"),hidden=False)
        counts=comments.order_by().values("petition_id").annotate(total=Count("pk")).values("total")
        media_rows=PetitionMedia.objects.filter(petition__share_images=True,kind__in=["image","video"]).only(
            "id","petition_id","kind","mime","state")
        rows=filtered(public(),r).select_related("department","owner__citizenprofile").annotate(
            support_count=Count("communityinteraction"),
            has_supported=Exists(CommunityInteraction.objects.filter(petition_id=OuterRef("pk"),user=r.user)),
            visible_comments=Coalesce(counts,0),
        ).prefetch_related("departmenttask_set__department",Prefetch("petitionmedia_set",queryset=media_rows,to_attr="shared_media"))
        return Response([render(p,r.user,True) for p in rows])
    def retrieve(self,r,pk=None):
        return Response(render(get_object_or_404(public(),pk=pk),r.user,True,True))
    @action(detail=True,methods=["post"])
    @transaction.atomic
    def interact(self,r,pk=None):
        p=get_object_or_404(public().select_for_update(),pk=pk)
        op=r.data.get("op")
        if op=="support":
            if r.data.get("value") is True:
                CommunityInteraction.objects.get_or_create(user=r.user,petition=p)
            else:
                CommunityInteraction.objects.filter(user=r.user,petition=p).delete()
        elif op=="comment":
            text=body(r)
            if CONTACT.search(text) or p.communitycomment_set.filter(author=r.user,body=text).exists():
                raise ValidationError("Remove personal details or repeated comments.")
            CommunityComment.objects.create(author=r.user,petition=p,body=text)
        elif op=="remove":
            c=get_object_or_404(p.communitycomment_set,author=r.user,pk=r.data.get("comment"))
            c.hidden=True
            c.save()
        elif op=="report":
            comment=get_object_or_404(p.communitycomment_set,pk=r.data["comment"]) if r.data.get("comment") else None
            Report.objects.get_or_create(petition=p,comment=comment,user=r.user,defaults=dict(reason=body(r)[:400]))
        else:
            raise ValidationError()
        return Response(render(p,r.user,True,True))

class Files(viewsets.ViewSet):
    def retrieve(self,r,pk=None):
        allowed=Q(petition__in=visible(r.user))
        if r.user.role=="citizen":
            allowed |= Q(petition__in=public().filter(share_images=True),kind__in=["image","video"])
        m=get_object_or_404(PetitionMedia.objects.filter(allowed),pk=pk)
        response=HttpResponse(media.read(m),content_type=m.mime)
        response["Cache-Control"]="private, no-store"
        response["Content-Security-Policy"]="default-src 'none'; sandbox"
        if m.kind=="document":
            response["Content-Disposition"]='attachment; filename="evidence.pdf"'
        return response

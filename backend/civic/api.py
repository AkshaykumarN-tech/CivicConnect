import os,re
from django.db import transaction
from django.db.models import Count,Q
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
from .domain import LEVELS,CONTACT,NEXT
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
        fields=["id","title","description","location","share_location","share_images","visibility","suggestion"]
    def validate(self,d):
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
        location=p.location if not feed or p.share_location else "",created=p.created)
    if feed:
        comments=p.communitycomment_set.filter(hidden=False)
        data.update(alias=p.owner.citizenprofile.alias,supports=p.communityinteraction_set.count(),
            supported=p.communityinteraction_set.filter(user=u).exists(),comment_count=comments.count(),
            media=[item(m) for m in p.petitionmedia_set.filter(kind__in=["image","video"])] if p.share_images else [])
        if detail:
            data["comments"]=[dict(id=c.id,alias=c.author.citizenprofile.alias,body=c.body,mine=c.author_id==u.pk,created=c.created) for c in comments.select_related("author__citizenprofile").order_by("created")]
        return data
    job=getattr(p,"aiprocessingjob",None)
    data.update(version=p.version,assignee=p.assignee_id,processing=job.state if job else None,suggestion=p.suggestion_id,
        duplicate=p.duplicatematch_set.filter(other__in=visible(u)).exists() if u.role!="citizen" else False)
    if detail:
        data.update(media=[item(m,True) for m in p.petitionmedia_set.all()],share_images=p.share_images,share_location=p.share_location,
            feedback=p.feedback,history=list(p.petitionstatushistory_set.order_by("pk").values("previous","status","remarks","created")))
        if u.role!="citizen":
            data.update(steps=job.steps if job else {},next=NEXT.get(p.status,[]) if p.status not in ("SUBMITTED","PROCESSING") else [],
                matches=[dict(id=d.pk,ref=d.other.ref,other=d.other_id,score=d.score,confirmed=d.confirmed,status=d.other.status)
                    for d in p.duplicatematch_set.filter(other__in=visible(u)).select_related("other")],
                officers=list(User.objects.filter(officer__departments=p.department,is_active=True,officer__isnull=False).values("id","username")) if p.department else [])
    return data

def filtered(q,r):
    params=r.query_params
    term=params.get("q","")[:160]
    if term:
        q=q.filter(Q(title__icontains=term)|Q(description__icontains=term)|Q(ref__icontains=term))
    for name in ["department","urgency","status"]:
        if params.get(name):
            q=q.filter(**{name+"__name" if name=="department" else name:params[name]})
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
        return Response([render(p,r.user) for p in filtered(visible(r.user),r).select_related("department","aiprocessingjob")])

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
            d=get_object_or_404(p.duplicatematch_set.filter(other__in=visible(r.user)),pk=r.data.get("match"))
            if type(r.data.get("confirmed"))!=bool:
                raise ValidationError()
            d.confirmed=r.data["confirmed"]
            d.save()
            AuditLog.objects.create(actor=r.user,petition=p,action=f"Duplicate {d.pk} {d.confirmed}")
            return Response({"saved":True})
        if status in ("REJECTED","CLOSED"):
            raise Conflict()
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
                p.department=None if op=="reject_route" else get_object_or_404(Department,pk=r.data.get("department"),active=True)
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
        return Response([render(p,r.user,True) for p in filtered(public(),r).select_related("department","owner__citizenprofile")])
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

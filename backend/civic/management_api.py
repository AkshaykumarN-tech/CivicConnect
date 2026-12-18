from django.db import transaction
from django.db.models import Count,Q,Min,Case,When,Value
from django.utils import timezone
from .performance import performance
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import serializers,permissions
from .accounts import Admin
from .models import *
from .workflow import visible,inbox_for,settings_row
from .readiness import integrations,stage_metrics

class Departments(APIView):
    permission_classes=[permissions.AllowAny]
    def get(self,r):
        qs=Department.objects.all() if r.user.is_superuser else Department.objects.filter(active=True)
        return Response(list(qs.order_by("name").values()))

class Inbox(APIView):
    def get(self,r):
        rows=list(inbox_for(r.user).values("id","created","message","read","petition_id","petition__ref","petition__owner_id"))
        if r.query_params.get("workspace")=="1":
            from .accounts import profile
            return Response(dict(messages=rows,user=profile(r.user)))
        return Response(rows)

    def post(self,r):
        rows=inbox_for(r.user).filter(read=False)
        if r.data.get("all") is True:
            # Keep notifications delivered after this inbox snapshot unread.
            through=serializers.IntegerField(min_value=1).run_validation(r.data.get("through"))
            rows=rows.filter(pk__lte=through)
        else:
            pk=serializers.IntegerField(min_value=1).run_validation(r.data.get("id"))
            rows=rows.filter(pk=pk)
        return Response({"saved":True,"updated":rows.update(read=True)})

class Analytics(APIView):
    def get(self,r):
        qs=visible(r.user).exclude(status="DRAFT")
        def groups(field):
            return [{"name":row[field] or "Unassigned","value":row["n"]} for row in qs.values(field).annotate(n=Count("id")).order_by("-n")]
        result=dict(total=qs.count(),pending=qs.filter(status__in=["UNDER_REVIEW","SUBMITTED","PROCESSING","ASSIGNED","AWAITING_INFORMATION"]).count(),
            progress=qs.filter(status="IN_PROGRESS").count(),resolved=qs.filter(status__in=["RESOLVED","CLOSED"]).count(),
            critical=qs.filter(urgency="CRITICAL").count(),high=qs.filter(urgency="HIGH").count(),unassigned=qs.filter(assignee=None).count(),
            departments=groups("department__name"),urgency=groups("urgency"),visibility=groups("visibility"))
        if r.user.role!="citizen":
            days=serializers.IntegerField(min_value=1,max_value=365).run_validation(r.query_params.get("days",7))
            records=qs.values("pk","department__name","submitted","status","rating").annotate(
                first_resolution=Min("petitionstatushistory__created",filter=Q(petitionstatushistory__status="RESOLVED")),
                has_feedback=Case(When(feedback="",then=Value(False)),default=Value(True)))
            result["performance"]=performance(records.iterator(),timezone.now(),days)
            result["duplicates"]=DuplicateMatch.objects.filter(petition__in=qs,other__in=qs).count()
        if r.user.is_superuser:
            jobs=AIProcessingJob.objects.filter(state__in=["COMPLETE","NEEDS_REVIEW","FAILED"])
            n=jobs.count()
            success=jobs.filter(state="COMPLETE").count()
            ms=[sum(x.get("ms",0) for x in steps.values()) for steps in jobs.values_list("steps",flat=True)]
            result.update(users=User.objects.count(),officers=OfficerProfile.objects.count(),failures=n-success,
                completion=round(success*100/n,2) if n else None,mean_ms=round(sum(ms)/len(ms)) if ms else None)
        return Response(result)

class Manage(APIView):
    permission_classes=[Admin]
    def get(self,r):
        cfg=settings_row()
        recent=AIProcessingJob.objects.filter(state__in=["COMPLETE","NEEDS_REVIEW","FAILED"]).order_by("-updated").values_list("steps",flat=True)[:100]
        return Response(dict(integrations=integrations(cfg.enabled),stages=stage_metrics(recent),
            returned_tasks=list(DepartmentTask.objects.filter(status__in=DepartmentTask.REVIEW_STATES).values("id","petition_id","petition__ref","department__name")),
            staffing=list(Department.objects.filter(Q(petition__status="UNDER_REVIEW")|Q(departmenttask__status="UNDER_REVIEW")).exclude(
                officerprofile__user__is_active=True).values("name").annotate(waiting=Count("petition",filter=Q(petition__status="UNDER_REVIEW",petition__departmenttask__isnull=True),distinct=True)+Count("departmenttask",filter=Q(departmenttask__status="UNDER_REVIEW"),distinct=True)).filter(waiting__gt=0)),
            unrouted=list(Petition.objects.filter(status="UNDER_REVIEW",department=None,departmenttask__isnull=True).order_by(
                Case(When(urgency="CRITICAL",then=Value(0)),default=Value(1)),"created").values("id","title","ref","urgency")),
            applications=list(AuthorityRequest.objects.filter(status="PENDING").order_by("created").values(
                "id","user__email","full_name","designation","office","department__name","department__active","created")),
            users=[dict(id=u.pk,email=u.email,role=u.role,active=u.is_active,
            departments=list(u.officer.departments.values_list("id",flat=True)) if u.role=="officer" else []) for u in User.objects.select_related("officer").prefetch_related("officer__departments")],
            reports=list(Report.objects.filter(reviewed=False).values("id","reason","petition__ref","petition__title","comment__body")),
            logs=list(AuditLog.objects.order_by("-created").values("actor__username","action","created","petition__ref")[:100]),
            settings=ModelSettings.objects.values().get(pk=1)))

    @transaction.atomic
    def post(self,r):
        d=r.data
        op=d.get("op")
        target=d.get("id")
        if op=="department":
            name=serializers.CharField(max_length=100).run_validation(d.get("name"))
            dep=Department.objects.create(name=name) if not target else get_object_or_404(Department,pk=target)
            dep.active=serializers.BooleanField().run_validation(d.get("active",True))
            dep.name=name
            dep.save()
            target=dep.pk
        elif op in ("approve","decline"):
            request=get_object_or_404(AuthorityRequest.objects.select_for_update(),pk=target,status="PENDING")
            user=get_object_or_404(User.objects.select_for_update(),pk=request.user_id,is_superuser=False)
            if op=="approve":
                if not user.is_active or not request.department.active or user.role!="citizen":
                    raise ValidationError("Check account and department availability before approval.")
                OfficerProfile.objects.create(user=user).departments.add(request.department)
                request.status="APPROVED"
            else:
                request.status="DECLINED"
            request.save()
            Notification.objects.create(recipient=user,event=f"decision-{request.pk}",
                message=f"{request.department.name} officer access {request.status.lower()}.")
            Notification.objects.filter(petition=None,event=f"application-{request.pk}").update(read=True)
            target=f"{target} user {user.pk} department {request.department_id}"
        elif op=="account":
            user=get_object_or_404(User.objects.select_for_update(),pk=target,is_superuser=False)
            previous=set(Department.objects.filter(officerprofile__user=user).values_list("pk",flat=True))
            user.is_active=serializers.BooleanField().run_validation(d.get("active"))
            user.save()
            ids=serializers.ListField(child=serializers.IntegerField()).run_validation(d.get("departments"))
            deps=Department.objects.filter(id__in=ids,active=True)
            if deps.count()!=len(ids):
                raise ValidationError("Choose active departments.")
            if ids and AuthorityRequest.objects.filter(user=user,status__in=["PENDING","DECLINED"]).exists():
                raise ValidationError("Officer access requires an approved authority request.")
            if ids:
                OfficerProfile.objects.get_or_create(user=user)[0].departments.set(deps)
            else:
                OfficerProfile.objects.filter(user=user).delete()
                AuthorityRequest.objects.filter(user=user,status="APPROVED").update(status="REVOKED")
                CitizenProfile.objects.get_or_create(user=user)
            if previous!=set(ids):
                Notification.objects.create(recipient=user,event="officer-access",
                    message="Your department access changed. Check your profile." if ids else "Your officer access was removed.")
        elif op=="moderate":
            report=get_object_or_404(Report,pk=target,reviewed=False)
            if d.get("hide") is True:
                obj=report.comment or report.petition
                obj.hidden=True
                obj.save()
            report.reviewed=True
            report.save()
        elif op=="settings":
            cfg=settings_row()
            cfg.enabled=serializers.BooleanField().run_validation(d.get("enabled"))
            for k in ("match_threshold","route_threshold"):
                setattr(cfg,k,serializers.DecimalField(max_digits=4,decimal_places=3,min_value=0,max_value=1).run_validation(d.get(k)))
            cfg.save()
        else:
            raise ValidationError()
        AuditLog.objects.create(actor=r.user,action=f"Manage {op} {target}")
        return Response({"saved":True})

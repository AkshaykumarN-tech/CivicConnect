from django.db import transaction
from django.db.models import Count,Q
from django.shortcuts import get_object_or_404
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.exceptions import ValidationError
from rest_framework import serializers
from .accounts import Admin
from .models import *
from .workflow import visible,public,settings_row
from .readiness import integrations,stage_metrics

class Departments(APIView):
    def get(self,r):
        qs=Department.objects.all() if r.user.is_superuser else Department.objects.filter(active=True)
        return Response(list(qs.order_by("name").values()))

class Inbox(APIView):
    def rows(self,r):
        allowed=visible(r.user)
        if r.user.role=="citizen":
            allowed=allowed|public()
        return Notification.objects.filter(recipient=r.user,petition__in=allowed).order_by("-created")
    def get(self,r):
        return Response(list(self.rows(r).values("id","created","message","read","petition_id","petition__ref","petition__owner_id")))
    def post(self,r):
        self.rows(r).filter(pk=r.data.get("id")).update(read=True)
        return Response({"saved":True})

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
            users=[dict(id=u.pk,email=u.email,role=u.role,active=u.is_active,
            departments=list(u.officer.departments.values_list("id",flat=True)) if u.role=="officer" else []) for u in User.objects.all()],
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
        elif op=="account":
            user=get_object_or_404(User.objects.select_for_update(),pk=target,is_superuser=False)
            user.is_active=serializers.BooleanField().run_validation(d.get("active"))
            user.save()
            ids=serializers.ListField(child=serializers.IntegerField()).run_validation(d.get("departments"))
            deps=Department.objects.filter(id__in=ids,active=True)
            if deps.count()!=len(ids):
                raise ValidationError("Choose active departments.")
            if ids:
                OfficerProfile.objects.get_or_create(user=user)[0].departments.set(deps)
            else:
                OfficerProfile.objects.filter(user=user).delete()
                CitizenProfile.objects.get_or_create(user=user)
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

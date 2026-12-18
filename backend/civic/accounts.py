from django.contrib.auth import login,logout,authenticate
from django.contrib.auth.password_validation import validate_password
from django.middleware.csrf import get_token
from django.utils.decorators import method_decorator
from django.views.decorators.csrf import csrf_protect
from django.db import transaction
from rest_framework import serializers,permissions
from rest_framework.exceptions import ValidationError,AuthenticationFailed
from rest_framework.views import APIView
from rest_framework.response import Response
from rest_framework.throttling import ScopedRateThrottle
from .models import *
from .workflow import inbox_for

class Citizen(permissions.BasePermission):
    def has_permission(self,r,v):
        return r.user.is_authenticated and r.user.role=="citizen"

class Staff(permissions.BasePermission):
    def has_permission(self,r,v):
        return r.user.is_authenticated and r.user.role in ("admin","officer")

class Admin(permissions.BasePermission):
    def has_permission(self,r,v):
        return r.user.is_authenticated and r.user.is_superuser

class Credentials(serializers.Serializer):
    email=serializers.EmailField(max_length=150)
    password=serializers.CharField(max_length=256,trim_whitespace=False)

class Application(serializers.Serializer):
    full_name=serializers.CharField(max_length=100)
    designation=serializers.CharField(max_length=100)
    office=serializers.CharField(max_length=150)
    department=serializers.PrimaryKeyRelatedField(queryset=Department.objects.filter(active=True))

def profile(u):
    application=getattr(u,"application",None)
    return dict(application=dict(status=application.status,department=application.department.name) if application else None,
        id=u.pk,email=u.email,role=u.role,alias=u.citizenprofile.alias if hasattr(u,"citizenprofile") else u.role.title(),
        departments=list(u.officer.departments.values_list("name",flat=True)) if u.role=="officer" else [],
        unread=inbox_for(u).filter(read=False).count())

@method_decorator(csrf_protect,name="dispatch")
class Session(APIView):
    permission_classes=[permissions.AllowAny]
    throttle_classes=[ScopedRateThrottle]
    def get_throttles(self):
        if self.request.method=="POST":
            if not isinstance(self.request.data,dict):
                raise ValidationError("Expected an account request object.")
            self.throttle_scope=None if self.request.data.get("mode")=="logout" else "login"
        return super().get_throttles()

    def get(self,r):
        get_token(r)
        return Response(profile(r.user) if r.user.is_authenticated else {})

    @transaction.atomic
    def post(self,r):
        mode=r.data.get("mode")
        if mode=="logout":
            logout(r)
            get_token(r)
            return Response({})
        if mode=="refresh" and r.user.is_authenticated:
            r.session.cycle_key()
            return Response(profile(r.user))
        s=Credentials(data=r.data)
        s.is_valid(raise_exception=True)
        email=s.validated_data["email"].lower()
        password=s.validated_data["password"]
        if mode in ("register","authority"):
            if "role" in r.data or User.objects.filter(email__iexact=email).exists():
                raise ValidationError("Registration unavailable for this account.")
            validate_password_api(password,User(username=email,email=email))
            u=User.objects.create_user(username=email,email=email,password=password)
            CitizenProfile.objects.create(user=u)
            if mode=="authority":
                form=Application(data=r.data)
                form.is_valid(raise_exception=True)
                application=AuthorityRequest.objects.create(user=u,**form.validated_data)
                Notification.objects.bulk_create([
                    Notification(recipient_id=pk,event=f"application-{application.pk}",
                                 message=f"New authority application for {application.department.name}")
                    for pk in User.objects.filter(is_superuser=True,is_active=True).values_list("pk",flat=True)
                ])
        elif mode=="login":
            username=User.objects.filter(email__iexact=email).values_list("username",flat=True).first()
            u=authenticate(request=r,username=username or email,password=password)
            if not u or u.email.lower()!=email:
                raise AuthenticationFailed("Invalid credentials or inactive account.")
        else:
            raise ValidationError("Invalid action.")
        login(r,u)
        get_token(r)
        return Response(profile(u))

def validate_password_api(password,user):
    from django.core.exceptions import ValidationError as DjangoError
    try:
        validate_password(password,user)
    except DjangoError as e:
        raise ValidationError(e.messages)

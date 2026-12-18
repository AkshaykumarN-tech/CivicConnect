import uuid
from django.contrib.auth.models import AbstractUser
from django.db import models as m
from django.db.models import Q

def reference():
    return "CC-"+uuid.uuid4().hex[:12].upper()

class User(AbstractUser):
    id = m.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    email = m.EmailField(unique=True)
    google_sub = m.CharField(max_length=255, unique=True, null=True, editable=False)
    @property
    def role(self):
        return "admin" if self.is_superuser else "officer" if hasattr(self,"officer") else "citizen"

class Department(m.Model):
    name = m.CharField(max_length=100, unique=True)
    active = m.BooleanField(default=True)
    def __str__(self):
        return self.name

class CitizenProfile(m.Model):
    user = m.OneToOneField(User,on_delete=m.CASCADE)
    alias = m.CharField(max_length=60,default=reference)

class OfficerProfile(m.Model):
    user = m.OneToOneField(User,on_delete=m.CASCADE,related_name="officer")
    departments = m.ManyToManyField(Department)

class Stamp(m.Model):
    created = m.DateTimeField(auto_now_add=True)
    updated = m.DateTimeField(auto_now=True)
    class Meta:
        abstract = True

class AuthorityRequest(Stamp):
    user = m.OneToOneField(User,on_delete=m.CASCADE,related_name="application")
    department = m.ForeignKey(Department,on_delete=m.PROTECT)
    full_name = m.CharField(max_length=100)
    designation = m.CharField(max_length=100)
    office = m.CharField(max_length=150)
    status = m.CharField(max_length=12,default="PENDING",db_index=True)

class Petition(Stamp):
    id = m.UUIDField(primary_key=True,default=uuid.uuid4,editable=False)
    ref = m.CharField(max_length=20,unique=True,default=reference)
    owner = m.ForeignKey(User,on_delete=m.PROTECT)
    title = m.CharField(max_length=160)
    description = m.TextField()
    location = m.CharField(max_length=100,blank=True)
    pin = m.JSONField(null=True,blank=True)
    share_pin = m.BooleanField(default=False)
    share_location = m.BooleanField(default=False)
    share_images = m.BooleanField(default=False)
    visibility = m.CharField(max_length=8,db_index=True)
    suggestion = m.ForeignKey(Department,null=True,on_delete=m.SET_NULL,related_name="+")
    department = m.ForeignKey(Department,null=True,on_delete=m.PROTECT)
    assignee = m.ForeignKey(User,on_delete=m.PROTECT,null=True,related_name="assigned")
    status = m.CharField(max_length=32,default="DRAFT",db_index=True)
    submitted = m.DateTimeField(null=True)
    urgency = m.CharField(max_length=12,default="UNKNOWN",db_index=True)
    hidden = m.BooleanField(default=False)
    version = m.PositiveIntegerField(default=0)
    feedback = m.TextField(blank=True)
    rating = m.PositiveSmallIntegerField(null=True,blank=True)
    class Meta:
        constraints = [m.CheckConstraint(condition=Q(visibility__in=["PUBLIC","PRIVATE"]),name="explicit_visibility")]

class Record(Stamp):
    petition = m.ForeignKey(Petition,on_delete=m.CASCADE)
    class Meta:
        abstract = True

class PetitionMedia(Record):
    key = m.CharField(max_length=300)
    kind = m.CharField(max_length=20)
    mime = m.CharField(max_length=60)
    digest = m.CharField(max_length=64)
    cloud = m.BooleanField(default=False)
    state = m.CharField(max_length=30,default="READY")
    extracted = m.TextField(blank=True)
    class Meta:
        unique_together = ("petition","digest")

class Result(Stamp):
    petition = m.OneToOneField(Petition,on_delete=m.CASCADE)
    class Meta:
        abstract = True

class PetitionEmbedding(Result):
    vector = m.JSONField()
    model = m.CharField(max_length=200)

class PetitionClassification(Result):
    predictions = m.JSONField()

class UrgencyAssessment(Result):
    assessment = m.JSONField()

class DuplicateMatch(Record):
    location_match = m.BooleanField(default=False)
    other = m.ForeignKey(Petition,on_delete=m.CASCADE,related_name="matches")
    score = m.FloatField()
    confirmed = m.BooleanField(null=True)
    class Meta:
        unique_together = ("petition","other")

class DepartmentTask(Record):
    REVIEW_STATES = ("RETURNED","PENDING_REVIEW")
    department = m.ForeignKey(Department,on_delete=m.PROTECT)
    officer = m.ForeignKey(User,null=True,on_delete=m.PROTECT)
    score = m.FloatField(null=True)
    status = m.CharField(max_length=32,default="UNDER_REVIEW")
    class Meta:
        unique_together = ("petition","department")

class PetitionAssignment(Record):
    department = m.ForeignKey(Department,null=True,on_delete=m.PROTECT)
    officer = m.ForeignKey(User,null=True,on_delete=m.PROTECT)
    by = m.ForeignKey(User,on_delete=m.PROTECT,related_name="decisions")

class PetitionStatusHistory(Record):
    previous = m.CharField(max_length=32)
    status = m.CharField(max_length=32)
    actor = m.ForeignKey(User,on_delete=m.PROTECT,null=True)
    remarks = m.TextField(blank=True)

class Notification(Stamp):
    petition = m.ForeignKey(Petition,null=True,on_delete=m.CASCADE)
    recipient = m.ForeignKey(User,on_delete=m.CASCADE)
    message = m.CharField(max_length=200)
    event = m.CharField(max_length=80)
    read = m.BooleanField(default=False)
    class Meta:
        unique_together = ("petition","recipient","event")

class CommunityComment(Record):
    author = m.ForeignKey(User,on_delete=m.PROTECT)
    body = m.CharField(max_length=600)
    hidden = m.BooleanField(default=False)

class CommunityInteraction(Record):
    user = m.ForeignKey(User,on_delete=m.CASCADE)
    class Meta:
        unique_together = ("petition","user")

class Report(Record):
    user = m.ForeignKey(User,on_delete=m.CASCADE)
    comment = m.ForeignKey(CommunityComment,null=True,on_delete=m.CASCADE)
    reason = m.CharField(max_length=400)
    reviewed = m.BooleanField(default=False)

class AuditLog(Stamp):
    actor = m.ForeignKey(User,on_delete=m.PROTECT,null=True)
    petition = m.ForeignKey(Petition,on_delete=m.PROTECT,null=True)
    action = m.CharField(max_length=200)

class AIProcessingJob(Result):
    state = m.CharField(max_length=32,default="QUEUED",db_index=True)
    steps = m.JSONField(default=dict)
    attempts = m.PositiveIntegerField(default=0)

class ModelSettings(m.Model):
    enabled = m.BooleanField(default=True)
    route_threshold = m.FloatField(default=0.75)
    match_threshold = m.FloatField(default=0.84)

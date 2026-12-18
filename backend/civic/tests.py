import os,uuid,io,tempfile
from unittest.mock import patch
from django.test import override_settings
from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework.test import APITestCase,APIClient
from django.core.cache import cache
from .models import *
from .workflow import run_one

@override_settings(MEDIA_ROOT=tempfile.gettempdir()+"/civic-tests")
class Workflow(APITestCase):
    def setUp(self):
        cache.clear()
        self.env=patch.dict(os.environ,{"CIVIC_GEMINI_DIR":"","CLOUDINARY_URL":"","E5_PATH":"test","ALLOW_EXTERNAL_AI":"0","ALLOW_PRIVATE_AI":"1"})
        self.env.start()
        self.addCleanup(self.env.stop)
        self.a,self.b,self.staff,self.outside,self.admin=[User.objects.create_user(username=i,email=i+"@example.test") for i in "abcde"]
        self.admin.is_superuser=True
        self.admin.save()
        for u in (self.a,self.b):
            CitizenProfile.objects.create(user=u)
        self.dep=Department.objects.get(name="Electricity")
        OfficerProfile.objects.create(user=self.staff).departments.add(self.dep)
        OfficerProfile.objects.create(user=self.outside).departments.add(Department.objects.get(name="Public Health"))
        self.use(self.a)
        self.data=dict(id=str(uuid.uuid4()),title="Fault on road",description="Exposed live wires near a park",visibility="PRIVATE")
        self.url="/api/petitions/"+self.data["id"]+"/"

    def use(self,user):
        self.client.force_authenticate(user)

    def post(self,url,d,expected=200):
        r=self.client.post(url,d,format="json")
        self.assertEqual(r.status_code,expected,r.content[:300])
        return r.data

    def draft(self,**changes):
        return self.post("/api/petitions/",{**self.data,**changes},201)

    def submit(self,**changes):
        p=self.draft(**changes)
        return self.post(self.url+"submit/",{"version":p["version"]})

    def process(self):
        with patch("civic.adapters.classify",return_value=[dict(name="Electricity",score=.95)]),patch("civic.adapters.embed",return_value=[1.,0.]),patch("civic.adapters.summarize",return_value={"summary":"test fixture"}):
            self.assertTrue(run_one())

    def review(self,expected=200,**values):
        return self.post(self.url+"review/",{"version":Petition.objects.get().version,**values},expected)

    def test_notification_scope_and_snapshot(self):
        first=Notification.objects.create(recipient=self.a,event="access",message="Account updated")
        second=Notification.objects.create(recipient=self.a,event="later",message="New update")
        other=Notification.objects.create(recipient=self.b,event="access",message="Other account")
        self.assertEqual(self.post("/api/inbox/",dict(id=other.pk))["updated"],0)
        self.post("/api/inbox/",dict(all=True),400)
        self.assertEqual(self.post("/api/inbox/",dict(all=True,through=first.pk))["updated"],1)
        rows=self.client.get("/api/inbox/?workspace=1").data
        self.assertEqual(rows["user"]["unread"],1)
        self.assertEqual([n["id"] for n in rows["messages"] if not n["read"]],[second.pk])
        other.refresh_from_db()
        self.assertFalse(other.read)

    def test_assignment_notification_scope(self):
        self.submit()
        self.process()
        self.use(self.staff)
        self.review(op="assign",officer=str(self.staff.pk))
        self.assertEqual(self.client.get("/api/inbox/").data[0]["message"],"Assigned to you")
        self.use(self.a)
        self.assertNotContains(self.client.get("/api/inbox/"),"Assigned to you")
        self.use(self.admin)
        self.review(op="transfer",department=Department.objects.get(name="Public Health").pk,body="Review")
        self.use(self.staff)
        self.assertEqual(self.client.get("/api/inbox/").data,[])
        self.assertEqual(self.client.get("/api/session/").data["unread"],0)

    def test_private(self):
        self.submit()
        self.process()
        self.assertEqual(Petition.objects.get().urgency,"CRITICAL")
        self.assertFalse(run_one())
        self.review(403,op="remark",body="hello")
        for user in [self.b,self.outside]:
            self.use(user)
            self.assertEqual(self.client.get(self.url).status_code,404)
            self.assertEqual(self.client.get("/api/petitions/").data,[])
            self.assertEqual(self.client.get("/api/analytics/").data["total"],0)
        self.use(self.b)
        self.assertEqual(self.client.get("/api/feed/").data,[])
        self.assertEqual(self.client.get(self.url.replace("petitions","feed")).status_code,404)
        self.post(self.url.replace("petitions","feed")+"interact/",{"op":"support","value":True},404)
        self.use(self.staff)
        self.review(409,op="status",status="RESOLVED")
        self.review(op="assign",officer=str(self.staff.pk))
        self.review(409,op="status",status="IN_PROGRESS",version=0)
        self.review(op="status",status="IN_PROGRESS")
        self.review(400,op="status",status="RESOLVED")
        self.review(op="status",status="AWAITING_INFORMATION",body="Where?")
        self.use(self.a)
        self.post(self.url+"respond/",dict(body="North gate",version=Petition.objects.get().version))
        self.use(self.staff)
        self.review(op="status",status="RESOLVED",body="Repaired")
        self.use(self.a)
        self.assertEqual(self.client.get(self.url).data["history"][-1]["remarks"],"Repaired")
        self.assertTrue(Notification.objects.filter(recipient=self.a,message__contains="RESOLVED").exists())

    def test_performance_scope_and_rating(self):
        self.submit(visibility="PUBLIC")
        self.process()
        self.use(self.staff)
        self.review(op="assign",officer=str(self.staff.pk))
        self.review(op="status",status="IN_PROGRESS")
        self.review(op="status",status="RESOLVED",body="Repaired")
        self.use(self.a)
        payload=dict(body="Thanks",version=Petition.objects.get().version)
        self.post(self.url+"respond/",dict(payload,rating=6),400)
        self.post(self.url+"respond/",dict(payload,rating=5))
        self.assertNotIn("performance",self.client.get("/api/analytics/").data)
        self.assertNotIn("rating",self.client.get(self.url.replace("petitions","feed")).data)
        self.use(self.outside)
        self.assertEqual(self.client.get("/api/analytics/").data["performance"]["departments"],[])
        self.use(self.staff)
        self.assertEqual(self.client.get("/api/analytics/?days=0").status_code,400)
        report=self.client.get("/api/analytics/?days=14").data["performance"]
        self.assertEqual(report["overall"]["satisfaction"],5)
        self.assertEqual(report["overall"]["timed"],1)
        self.assertEqual(report["days"],14)
        self.assertNotIn("Thanks",str(report))

    def test_pin_privacy(self):
        point=dict(lat=13.08271,lng=80.27072)
        self.submit(visibility="PUBLIC",pin=point,share_location=True)
        self.assertEqual(self.client.get(self.url).data["pin"],point)
        self.use(self.b)
        self.assertIsNone(self.client.get("/api/feed/").data[0]["pin"])
        self.assertEqual(self.client.get(self.url).status_code,404)

    def test_public_pin_rounding(self):
        point=dict(lat=13.08271,lng=80.27072)
        self.submit(visibility="PUBLIC",pin=point,share_pin=True)
        self.process()
        self.use(self.staff)
        self.assertEqual(self.client.get(self.url).data["pin"],point)
        self.use(self.b)
        for res in [self.client.get("/api/feed/"),self.client.get(self.url.replace("petitions","feed"))]:
            self.assertNotContains(res,"13.08271")
            self.assertContains(res,"13.08")

    def test_public(self):
        self.submit(visibility="PUBLIC")
        self.process()
        self.use(self.b)
        feed=self.url.replace("petitions","feed")
        listing=self.client.get("/api/feed/")
        self.assertEqual(listing.status_code,200,listing.data)
        self.assertEqual([str(row["id"]) for row in listing.data],[self.data["id"]])
        detail=self.client.get(feed)
        self.assertEqual(detail.status_code,200,detail.data)
        self.assertNotIn("owner",detail.data)
        for _ in range(2):
            self.post(feed+"interact/",dict(op="support",value=True))
        self.assertEqual(CommunityInteraction.objects.count(),1)
        self.post(feed+"interact/",dict(op="comment",body="x@example.test"),400)
        self.post(feed+"interact/",dict(op="comment",body="I agree"))
        self.post(feed+"interact/",dict(op="comment",body="I agree"),400)
        self.assertEqual(Petition.objects.get().urgency,"CRITICAL")
        self.assertEqual(self.client.get(self.url).status_code,404)

    def test_staff_summary_retry(self):
        from .gemini import ServiceError
        self.submit(visibility="PUBLIC")
        result={"summary":"Officer fixture","issue":"Wires","location":"","action":"","evidence":""}
        with patch("civic.adapters.classify",return_value=[dict(name="Electricity",score=.95)]) as classify, \
             patch("civic.adapters.embed",return_value=[1.,0.]), \
             patch("civic.adapters.summarize",side_effect=[ServiceError("Quota reached"),result]):
            self.assertTrue(run_one())
            self.use(self.staff)
            self.assertTrue(self.client.get(self.url).data["steps"]["summary"]["retryable"])
            self.review(op="retry")
            self.assertTrue(run_one())
            classify.assert_called_once()
        self.assertEqual(self.client.get(self.url).data["steps"]["summary"]["value"],result)
        self.use(self.a)
        self.assertNotIn("steps",self.client.get(self.url).data)
        self.assertNotContains(self.client.get(self.url.replace("petitions","feed")),"Officer fixture")

    def test_manual_and_retry(self):
        self.submit()
        self.post(self.url+"submit/",{"version":0})
        self.assertEqual(AIProcessingJob.objects.count(),1)
        with patch("civic.adapters.classify",side_effect=TimeoutError),patch("civic.adapters.embed",side_effect=ValueError):
            run_one()
        self.assertIsNone(Petition.objects.get().department)
        self.use(self.admin)
        self.review(op="retry")
        self.process()
        self.assertEqual(UrgencyAssessment.objects.count(),1)
        self.assertEqual(Petition.objects.get().department,self.dep)
        self.assertEqual(PetitionStatusHistory.objects.filter(status="UNDER_REVIEW").count(),2)
        self.review(400,op="transfer",department=self.dep.pk,body="Same department")

    def test_routing_exceptions_and_authority(self):
        self.submit(suggestion=Department.objects.get(name="Water Supply").pk)
        self.process()
        p=Petition.objects.get()
        self.assertEqual(p.urgency,"CRITICAL")
        self.assertIsNone(p.department)
        self.use(self.admin)
        self.review(op="transfer",department=self.dep.pk,body="Electrical risk confirmed")
        self.use(self.staff)
        self.review(403,op="transfer",department=Department.objects.get(name="Public Health").pk,body="Correction")
        self.review(op="reject_route",body="Please verify the affected area")
        self.assertIsNone(Petition.objects.get().department)
        self.use(self.admin)
        self.review(op="retry")
        self.process()
        self.assertIsNone(Petition.objects.get().department)

    def test_parallel_departments(self):
        sanitation=Department.objects.get(name="Sanitation and Waste Management")
        roads=Department.objects.get(name="Roads and Infrastructure")
        self.staff.officer.departments.set([sanitation])
        self.outside.officer.departments.set([roads])
        self.submit(title="Street issue",description="Drainage leakage and due to that road got damaged")
        def classify(text,issue=False):
            if not issue:
                return [dict(name="Electricity",score=.99)]
            return [dict(name=sanitation.name if "Drainage" in text else roads.name,score=.93)]
        with patch("civic.adapters.classify",side_effect=classify),patch("civic.adapters.embed",return_value=[1.,0.]), \
             patch("civic.adapters.summarize",return_value={}):
            self.assertTrue(run_one())
        first=DepartmentTask.objects.get(department=sanitation)
        second=DepartmentTask.objects.get(department=roads)
        self.assertEqual(DepartmentTask.objects.count(),2)
        self.use(self.b)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.use(self.staff)
        self.review(403,op="task",task=second.pk,action="accept")
        self.review(400,op="status",status="REJECTED",body="Cannot bypass")
        for officer,task in [(self.staff,first),(self.outside,second)]:
            self.use(officer)
            self.assertEqual(len(self.client.get("/api/petitions/").data),1)
            self.assertTrue(Notification.objects.filter(recipient=officer).exists())
            self.review(op="task",task=task.pk,action="accept")
            self.review(op="task",task=task.pk,action="start")
            self.assertEqual(Petition.objects.get().status,"IN_PROGRESS")
            self.review(op="task",task=task.pk,action="resolve",body="Repair completed")
            if officer==self.staff:
                self.assertEqual(Petition.objects.get().status,"IN_PROGRESS")
        self.assertEqual(Petition.objects.get().status,"RESOLVED")
        self.use(self.a)
        rows=self.client.get(self.url).data["tasks"]
        self.assertEqual(len(rows),2)
        self.assertNotIn("score",rows[0])

    def test_partial_route_holds_uncertain_issue(self):
        roads=Department.objects.get(name="Roads and Infrastructure")
        sanitation=Department.objects.get(name="Sanitation and Waste Management")
        self.staff.officer.departments.set([roads])
        self.outside.officer.departments.set([sanitation])
        self.submit(title="Street issue",description="Drainage leakage and due to that road got damaged")
        def classify(text,issue=False):
            if "Drainage" in text:
                return [dict(name="Water Supply",score=.631)]
            return [dict(name=roads.name,score=.82)]
        with patch("civic.adapters.classify",side_effect=classify),patch("civic.adapters.embed",return_value=[1.,0.]):
            self.assertTrue(run_one())
        held=DepartmentTask.objects.get(department=sanitation)
        self.assertEqual(held.status,"PENDING_REVIEW")
        self.use(self.outside)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.assertFalse(Notification.objects.filter(recipient=self.outside).exists())
        self.use(self.staff)
        self.review(403,op="task",action="dismiss",task=held.pk,body="No")
        task=DepartmentTask.objects.get(department=roads)
        for action in ("accept","start","resolve"):
            self.review(op="task",task=task.pk,action=action,body="Road repair")
        self.assertEqual(Petition.objects.get().status,"IN_PROGRESS")
        self.use(self.admin)
        self.assertEqual(self.client.get("/api/manage/").data["returned_tasks"][0]["id"],held.pk)
        self.review(op="task",action="redirect",task=held.pk,department=sanitation.pk,body="Verified the drainage report")
        self.use(self.outside)
        self.assertEqual(self.client.get(self.url).status_code,200)

    def test_existing_road_damage_recovery(self):
        from .workflow import recover_unstaffed_routes
        roads=Department.objects.get(name="Roads and Infrastructure")
        self.staff.officer.departments.set([roads])
        self.submit(title="Road damage due to drainage",description="Please repair the affected area.")
        p=Petition.objects.get()
        p.status="UNDER_REVIEW"
        p.save()
        job=p.aiprocessingjob
        job.state="NEEDS_REVIEW"
        job.steps={"language":{"ok":True,"value":{"text":p.title,"source":"eng_Latn"}},
                   "classification":{"ok":True,"value":[dict(name="Water Supply",score=.63)]}}
        job.save()
        with patch("civic.adapters.classify",return_value=[dict(name=roads.name,score=.82)]) as classify:
            self.assertEqual(recover_unstaffed_routes(),1)
            self.assertEqual(recover_unstaffed_routes(),0)
            classify.assert_called_once_with("road got damaged",issue=True)
        self.use(self.staff)
        self.assertEqual(len(self.client.get("/api/petitions/").data),1)
        self.assertTrue(Notification.objects.filter(petition=p,recipient=self.staff).exists())
        task=DepartmentTask.objects.get(petition=p,department=roads)
        self.review(op="task",task=task.pk,action="accept")
        self.assertEqual(recover_unstaffed_routes(),0)

    def test_recover_missing_roads_task_without_overriding_staff(self):
        from .workflow import recover_unstaffed_routes,record
        roads=Department.objects.get(name="Roads and Infrastructure")
        sanitation=Department.objects.get(name="Sanitation and Waste Management")
        self.submit(title="Road damage due to drainage",description="Please inspect.")
        p=Petition.objects.get()
        record(p,None,"PROCESSING",internal=True)
        p.department=sanitation
        record(p,None,"UNDER_REVIEW",action="Automatic routing",internal=True)
        job=p.aiprocessingjob
        job.state="NEEDS_REVIEW"
        job.steps={"language":{"ok":True,"value":{"text":p.title,"source":"eng_Latn"}}}
        job.save()
        with patch("civic.adapters.classify",return_value=[dict(name=roads.name,score=.82)]):
            decision=PetitionAssignment.objects.create(petition=p,department=sanitation,by=self.admin)
            self.assertEqual(recover_unstaffed_routes(),0)
            decision.delete()
            self.assertEqual(recover_unstaffed_routes(),1)
            self.assertEqual(recover_unstaffed_routes(),0)
        self.assertSetEqual(set(p.departmenttask_set.values_list("department_id",flat=True)),{roads.pk,sanitation.pk})

    def test_compact_road_issue_access(self):
        roads=Department.objects.get(name="Roads and Infrastructure")
        self.staff.officer.departments.set([roads])
        self.outside.officer.departments.set([Department.objects.get(name="Sanitation and Waste Management")])
        self.submit(title="Street issue",description="Road damage due to drainage")
        def classify(text,issue=False):
            return [dict(name=roads.name,score=.82)] if issue else [dict(name="Water Supply",score=.98)]
        with patch("civic.adapters.classify",side_effect=classify),patch("civic.adapters.embed",return_value=[1.,0.]):
            self.assertTrue(run_one())
        self.use(self.staff)
        self.assertEqual(self.client.get(self.url).status_code,200)
        self.use(self.outside)
        self.assertEqual(self.client.get(self.url).status_code,404)

    def test_legacy_routing(self):
        from .workflow import recover_unstaffed_routes
        self.submit()
        self.process()
        Petition.objects.update(department=None)
        self.assertEqual(recover_unstaffed_routes(),1)
        self.assertEqual(recover_unstaffed_routes(),0)
        self.assertEqual(Petition.objects.get().department,self.dep)

    def test_duplicate_retry_keeps_earlier_reference(self):
        from .workflow import duplicates
        self.data["location"]="Cedar Ward"
        self.submit()
        older=Petition.objects.get()
        self.data["id"]=str(uuid.uuid4())
        self.url="/api/petitions/"+self.data["id"]+"/"
        self.submit()
        newer=Petition.objects.exclude(pk=older.pk).get()
        with patch("civic.adapters.embed",return_value=[1.,0.]):
            duplicates(newer,newer.description,.84)
            duplicates(older,older.description,.84)
            match=DuplicateMatch.objects.get()
            self.assertEqual((match.petition_id,match.other_id),(newer.pk,older.pk))
            match.confirmed=False
            match.save()
            duplicates(newer,newer.description,.84)
            self.assertFalse(DuplicateMatch.objects.get().confirmed)

    def test_duplicate(self):
        self.submit(location="Cedar Ward")
        self.process()
        self.data["id"]=str(uuid.uuid4())
        self.url="/api/petitions/"+self.data["id"]+"/"
        self.submit(location="cedar   WARD")
        self.process()
        self.assertEqual(DuplicateMatch.objects.count(),1)
        self.assertEqual(Petition.objects.count(),2)
        self.assertNotIn("matches",self.client.get(self.url).data)

    def test_location_blocks_duplicate_even_for_identical_text(self):
        from .workflow import duplicates
        from importlib import import_module
        from django.apps import apps
        from django.db import connection
        self.submit(location="Cedar Ward")
        first=Petition.objects.get()
        self.data["id"]=str(uuid.uuid4())
        self.url="/api/petitions/"+self.data["id"]+"/"
        self.submit(location="Oak Ward")
        second=Petition.objects.exclude(pk=first.pk).get()
        with patch("civic.adapters.embed",return_value=[1.,0.]):
            duplicates(second,second.description,.84)
            duplicates(first,first.description,.84)
            duplicates(second,second.description,.84)
        self.assertFalse(DuplicateMatch.objects.exists())
        # Simulate an old match before the location migration.
        old=DuplicateMatch.objects.create(petition=second,other=first,score=1,confirmed=True)
        migration=import_module("civic.migrations.0009_duplicate_location")
        migration.classify_existing(apps,connection.schema_editor())
        old.refresh_from_db()
        self.assertTrue(old.confirmed)
        self.assertFalse(old.location_match)
        self.use(self.admin)
        self.assertFalse(self.client.get(self.url).data["matches"])
        self.assertFalse(any(row["duplicate"] for row in self.client.get("/api/petitions/").data))
        self.assertEqual(self.client.get("/api/analytics/").data["duplicates"],0)

    def test_validation(self):
        for bad in [dict(title=" "),dict(visibility=""),dict(location="123"),dict(description="x"*8001),dict(visibility="PUBLIC",description="test@invalid.test")]:
            self.post("/api/petitions/",{**self.data,**bad},400)
        self.draft(description="")
        self.post(self.url+"submit/",dict(version=0),400)
        self.assertEqual(self.client.get("/api/manage/").status_code,403)

    def test_visibility_locked(self):
        self.submit()
        self.post("/api/petitions/",{**self.data,"visibility":"PUBLIC"},409)
        self.assertFalse(self.client.get("/api/feed/").data)

    def test_files(self):
        from PIL import Image
        buf=io.BytesIO()
        Image.new("RGB",(16,16)).save(buf,"PNG")
        self.draft()
        def upload(*files):
            return self.client.post(self.url+"upload/",{"files":[SimpleUploadedFile("test",data,mime) for data,mime in files]},format="multipart")
        img=(buf.getvalue(),"image/png")
        for mime in ["image/png","application/pdf","video/mp4","audio/wav","text/plain"]:
            self.assertEqual(upload(img,(b"not valid",mime)).status_code,400)
        self.assertFalse(PetitionMedia.objects.exists())
        r=upload(img)
        self.assertEqual(r.status_code,201)
        self.assertEqual(upload(img).status_code,400)
        self.post(self.url+"submit/",dict(version=1),400)
        self.post(self.url+"submit/",dict(version=1,confirmed=True))
        self.use(self.b)
        self.assertEqual(self.client.get(f"/api/media/{PetitionMedia.objects.get().pk}/").status_code,404)

    def test_authority_and_existing_petition(self):
        from .workflow import recover_unstaffed_routes
        water=Department.objects.get(name="Water Supply")
        self.submit()
        with patch("civic.adapters.classify",return_value=[dict(name=water.name,score=.99)]), \
             patch("civic.adapters.embed",return_value=[1.,0.]),patch("civic.adapters.summarize",return_value={}):
            self.assertTrue(run_one())
        self.assertEqual(Petition.objects.get().department,water)
        client=APIClient()
        self.assertIn(water.pk,[d["id"] for d in client.get("/api/departments/").data])
        creds=dict(mode="authority",email="office@example.test",password="Strong-phrase-928!",
                   department=water.pk,full_name="Test Officer",office="Local council",designation="Engineer")
        response=client.post("/api/session/",creds,format="json")
        self.assertEqual(response.status_code,200,response.data)
        self.assertEqual(response.data["role"],"citizen")
        self.assertNotIn("application",response.data)
        self.assertNotIn("pending_applications",client.get("/api/analytics/").data)
        self.assertNotIn("application",client.get("/api/inbox/?workspace=1").data["user"])
        self.assertEqual(client.get(self.url).status_code,404)
        payload=dict(op="approve",id=AuthorityRequest.objects.get().pk)
        self.assertEqual(client.post("/api/manage/",payload,format="json").status_code,403)
        self.assertEqual(recover_unstaffed_routes(),0)
        self.use(self.admin)
        data=self.client.get("/api/manage/").data
        self.assertEqual(data["applications"][0]["user__email"],creds["email"])
        self.assertEqual(data["unrouted"],[])
        self.assertEqual(data["staffing"],[{"name":water.name,"waiting":1}])
        self.assertContains(self.client.get("/api/inbox/"),"New authority application")
        self.assertEqual(self.client.get("/api/analytics/").data["pending_applications"],1)
        self.post("/api/manage/",payload)
        self.assertNotContains(client.get("/api/inbox/"),"officer access")
        self.assertEqual(self.client.get("/api/analytics/").data["pending_applications"],0)
        self.assertTrue(self.client.get("/api/inbox/").data[0]["read"])
        self.post("/api/manage/",payload,404)
        self.assertEqual(client.get("/api/session/").data["role"],"officer")
        self.assertEqual(client.get(self.url).status_code,200)
        self.assertEqual(self.client.get("/api/manage/").data["staffing"],[])
        self.assertEqual(recover_unstaffed_routes(),0)
        self.assertEqual(Petition.objects.get().department,water)
        self.use(self.staff)
        self.assertEqual(self.client.get(self.url).status_code,404)
        self.use(self.admin)
        self.review(op="reject_route",body="Requires manual review")
        self.assertEqual(recover_unstaffed_routes(),0)
        self.assertEqual(client.get(self.url).status_code,404)

    def test_authority_decline_and_inactive_department(self):
        client=APIClient()
        creds=dict(mode="authority",email="candidate@example.test",password="Strong-phrase-928!",
                   department=self.dep.pk,full_name="Test Applicant",office="Council",designation="Engineer")
        self.dep.active=False
        self.dep.save()
        self.assertEqual(client.post("/api/session/",creds,format="json").status_code,400)
        self.assertFalse(User.objects.filter(email=creds["email"]).exists())
        self.dep.active=True
        self.dep.save()
        self.assertEqual(client.post("/api/session/",creds,format="json").status_code,200)
        application=AuthorityRequest.objects.get()
        self.use(self.admin)
        self.post("/api/manage/",dict(op="decline",id=application.pk))
        application.refresh_from_db()
        self.assertEqual(application.status,"DECLINED")
        self.assertNotIn("application",client.get("/api/session/").data)
        self.assertFalse(OfficerProfile.objects.filter(user=application.user).exists())
        self.assertEqual(client.get("/api/inbox/").data,[])

    def test_old_access_notices_admin_only(self):
        for user in (self.a,self.staff):
            for event in ("application-1","decision-1","officer-access"):
                Notification.objects.create(recipient=user,event=event,message="Officer access")
            self.use(user)
            self.assertEqual(self.client.get("/api/inbox/").data,[])
            self.assertEqual(self.client.get("/api/inbox/?workspace=1").data["user"]["unread"],0)
            self.assertEqual(self.client.get("/api/manage/").status_code,403)

    def test_feed_query_budget(self):
        from django.utils import timezone
        from django.db import connection
        from django.test.utils import CaptureQueriesContext
        for index in range(8):
            p=Petition.objects.create(owner=self.a,title=str(index),description="Street light",
                status="SUBMITTED",submitted=timezone.now(),visibility="PUBLIC",share_images=index==0)
            for user in (self.a,self.b):
                CommunityInteraction.objects.create(user=user,petition=p)
                CommunityComment.objects.create(author=user,petition=p,body="Test",hidden=user==self.b)
            PetitionMedia.objects.create(petition=p,kind="image",mime="image/png",key="fixture",digest="fixture")
        with CaptureQueriesContext(connection) as queries:
            response=self.client.get("/api/feed/?sort=popular")
        self.assertEqual(response.status_code,200)
        self.assertLessEqual(len(queries),6)
        self.assertEqual(len(response.data),8)
        for row in response.data:
            self.assertEqual((row["supports"],row["comment_count"],row["supported"]),(2,1,True))
            self.assertEqual(len(row["media"]),int(row["title"]=="0"))

    def test_session_limits_and_cache(self):
        client=APIClient()
        url="/api/session/"
        for path in (url,"/api/petitions/"):
            self.assertIn("no-store",client.get(path)["Cache-Control"])
        self.assertEqual(client.post(url,[],format="json").status_code,400)
        client.force_login(self.a)
        for index in range(10):
            self.assertEqual(client.post(url,{"mode":"invalid"},format="json").status_code,400)
        self.assertEqual(client.post(url,{"mode":"invalid"},format="json").status_code,429)
        self.assertEqual(client.post(url,{"mode":"logout"},format="json").status_code,200)
        self.assertEqual(client.get("/api/petitions/").status_code,403)

    def test_session(self):
        client=APIClient(enforce_csrf_checks=True)
        url="/api/session/"
        creds=dict(email="demo@example.test",password="Long-password-2026!",mode="register")
        self.assertEqual(client.get("/api/petitions/").status_code,403)
        self.assertEqual(client.post(url,creds,format="json").status_code,403)
        client.get(url)
        def send(**changes):
            return client.post(url,{**creds,**changes},format="json",HTTP_X_CSRFTOKEN=client.cookies["csrftoken"].value).status_code
        self.assertEqual(send(role="admin"),400)
        self.assertEqual(send(),200)
        self.assertEqual(send(),400)
        self.assertEqual(send(mode="logout"),200)
        self.assertEqual(send(mode="login",password="wrong"),403)
        self.assertEqual(send(mode="login"),200)
        User.objects.filter(email=creds["email"]).update(is_active=False)
        self.assertEqual(client.get("/api/petitions/").status_code,403)

    def test_voice_and_video(self):
        import subprocess,shutil
        from pathlib import Path
        from .media import extract_one
        if not shutil.which("ffmpeg") or not shutil.which("ffprobe"):
            self.skipTest("Requires FFmpeg and FFprobe")
        with tempfile.TemporaryDirectory() as temp:
            for fmt,source,mime in [("wav","sine=frequency=440","audio/wav"),("mp4","color=blue:s=64x64","video/mp4")]:
                path=Path(temp)/("sample."+fmt)
                subprocess.run(["ffmpeg","-loglevel","error","-f","lavfi","-i",source,"-t","1",str(path)],check=True)
                self.data["id"]=str(uuid.uuid4())
                self.url="/api/petitions/"+self.data["id"]+"/"
                self.draft()
                media=SimpleUploadedFile(path.name,path.read_bytes(),mime)
                response=self.client.post(self.url+"upload/",{"files":[media]},format="multipart")
                self.assertEqual(response.status_code,201,response.content[:150])
                if fmt=="wav":
                    with patch.dict(os.environ,{"WHISPER_MODEL":""}):
                        self.assertTrue(extract_one())
                    self.assertEqual(PetitionMedia.objects.get(kind="audio").state,"FAILED")
                    self.post("/api/petitions/",{**self.data,"description":"Manual correction for repeated power cuts","version":1})
                self.post(self.url+"submit/",dict(version=2 if fmt=="wav" else 1,confirmed=True))
                self.process()
                self.assertEqual(self.client.get(self.url).data["status"],"UNDER_REVIEW")

    def test_mixed_language_manual(self):
        self.submit(description="தமிழ் power outage")
        with patch("civic.adapters.embed",side_effect=TimeoutError):
            run_one()
        job=AIProcessingJob.objects.get()
        self.assertEqual(job.state,"NEEDS_REVIEW")
        self.assertFalse(job.steps["language"]["ok"])
        self.assertIsNone(job.petition.department)
        self.assertEqual(job.petition.description,"தமிழ் power outage")

    def test_private_summary_blocked(self):
        self.submit()
        with patch.dict(os.environ,{"ALLOW_PRIVATE_AI":"0","ALLOW_EXTERNAL_AI":"1"}), \
             patch("civic.adapters.summarize") as provider, \
             patch("civic.adapters.classify",side_effect=TimeoutError), \
             patch("civic.adapters.embed",side_effect=TimeoutError):
            run_one()
            provider.assert_not_called()
        summary=AIProcessingJob.objects.get().steps["summary"]
        self.assertIn("Private petition",summary["error"])
        self.assertFalse(summary["retryable"])

    def test_corrected_transcript_only_enters_triage(self):
        self.draft(description="")
        p=Petition.objects.get()
        raw="There is a broken wager pipe."
        corrected="There is a broken water pipe."
        PetitionMedia.objects.create(petition=p,kind="audio",mime="audio/wav",
                                     key="fixture.wav",digest="a"*64,extracted=raw)
        draft=self.post("/api/petitions/",{**self.data,"location":"Cedar Ward","title":"Street tap",
                        "description":corrected,"version":p.version})
        self.assertEqual(draft["media"][0]["extracted"],raw)
        self.post(self.url+"submit/",dict(version=draft["version"],confirmed=False),400)
        self.post(self.url+"submit/",dict(version=draft["version"],confirmed=True))
        with patch("civic.adapters.classify",return_value=[dict(name="Water Supply",score=.95)]) as classifier, \
             patch("civic.adapters.embed",return_value=[1.,0.]) as encoder, \
             patch("civic.adapters.summarize",return_value={"summary":corrected}) as summary:
            self.assertTrue(run_one())
            for adapter in (classifier,encoder,summary):
                adapter.assert_called_once_with("Street tap\n"+corrected)
        p.refresh_from_db()
        self.assertEqual(p.description,corrected)
        self.assertEqual(p.petitionmedia_set.get().extracted,raw)
        self.use(self.b)
        self.assertEqual(self.client.get(self.url).status_code,404)

    def test_storage_failure(self):
        from PIL import Image
        buf=io.BytesIO()
        Image.new("RGB",(10,10)).save(buf,"PNG")
        self.draft()
        with patch("civic.media.default_storage.save",side_effect=OSError):
            response=self.client.post(self.url+"upload/",{"files":[SimpleUploadedFile("a.png",buf.getvalue(),"image/png")]},format="multipart")
        self.assertEqual(response.status_code,400)
        self.assertFalse(PetitionMedia.objects.exists())
        self.assertEqual(Petition.objects.get().status,"DRAFT")

    def test_admin_processing_diagnostics(self):
        self.submit()
        self.process()
        for user in (self.a, self.staff):
            self.use(user)
            self.assertEqual(self.client.get("/api/manage/").status_code,403)
        self.use(self.admin)
        with patch.dict(os.environ, {"GEMINI_API_KEY":"sensitive-test-value"}):
            response=self.client.get("/api/manage/")
        self.assertEqual(response.status_code,200)
        self.assertNotIn(b"sensitive-test-value",response.content)
        rows={row["name"]:row for row in response.data["stages"]}
        self.assertEqual(rows["classification"]["success"],1)
        self.assertNotIn("value",rows["summary"])

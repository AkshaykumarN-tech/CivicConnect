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
        self.env=patch.dict(os.environ,{"CLOUDINARY_URL":"","E5_PATH":"test","ALLOW_EXTERNAL_AI":"0","ALLOW_PRIVATE_AI":"1"})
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
        self.assertEqual(PetitionStatusHistory.objects.filter(status="UNDER_REVIEW").count(),1)
        self.review(op="transfer",department=self.dep.pk,body="Verified")

    def test_duplicate(self):
        self.submit()
        self.process()
        self.data["id"]=str(uuid.uuid4())
        self.url="/api/petitions/"+self.data["id"]+"/"
        self.submit()
        self.process()
        self.assertEqual(DuplicateMatch.objects.count(),1)
        self.assertEqual(Petition.objects.count(),2)
        self.assertNotIn("matches",self.client.get(self.url).data)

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

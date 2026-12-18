"""Integration check on a disposable Django database with the mounted models."""
import os
import subprocess
import tempfile
from pathlib import Path
from unittest import skipUnless
from unittest.mock import patch
from uuid import uuid4

from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import override_settings
from rest_framework.test import APITestCase

from .media import extract_one
from .models import CitizenProfile, DuplicateMatch, Petition, User
from .workflow import run_one


@skipUnless(all(os.environ.get(key) for key in ("WHISPER_MODEL", "INDICBERT_PATH", "E5_PATH")),
            "Requires the voice deployment with trained models")
class LocalModelWorkflow(APITestCase):
    def test_issue_score_diagnostic(self):
        from .adapters import classify
        from .issues import issue_scores, qualified
        from .workflow import settings_row
        example="Drainage leakage and due to that road got damaged"
        scores=issue_scores(example,lambda text: classify(text,issue=True))
        self.assertEqual(len(scores),2)
        threshold=max(.75,float(settings_row().route_threshold))
        selected=qualified(scores,threshold)
        for item in scores:
            winner=item["predictions"][0]
            outcome="qualified" if item["subject"] in selected else "not selected"
            print(f"Issue check {item['subject']} | prediction {winner['name']} {winner['score']:.1%} | {outcome}")
        self.assertTrue(all(score>=threshold for score in selected.values()))


    @patch.dict(os.environ, {"CIVIC_GEMINI_DIR":"", "CLOUDINARY_URL": "", "ALLOW_EXTERNAL_AI": "0",
                             "ALLOW_PRIVATE_AI": "0", "MATCH_THRESHOLD": "0.84"})
    def test_audio_correction_and_duplicate_search(self):
        cache.clear()
        owner = User.objects.create_user(username="voice-test", email="voice@example.test")
        CitizenProfile.objects.create(user=owner)
        self.client.force_authenticate(owner)
        corrected = "There is a broken water pipe near the school. Please send a repair team."
        with tempfile.TemporaryDirectory() as folder, override_settings(MEDIA_ROOT=folder):
            path = Path(folder) / "synthetic.wav"
            subprocess.run(["espeak-ng", "-v", "en-us", "-s", "140", "-w", str(path), corrected],
                           timeout=20, check=True)
            for index in range(2):
                data = dict(id=str(uuid4()), title="Broken water pipe near school", location="Cedar Ward",
                            visibility="PRIVATE", description=corrected if index else "")
                url = "/api/petitions/" + data["id"] + "/"
                response = self.client.post("/api/petitions/", data, format="json")
                self.assertEqual(response.status_code, 201, response.data)
                if index == 0:
                    clip = SimpleUploadedFile("report.wav", path.read_bytes(), "audio/wav")
                    response = self.client.post(url+"upload/", {"files":[clip]}, format="multipart")
                    self.assertEqual(response.status_code, 201, response.data)
                    self.assertTrue(extract_one())
                    draft = self.client.get(url).data
                    self.assertEqual(draft["media"][0]["state"], "READY")
                    self.assertTrue(draft["media"][0]["extracted"].strip())
                    data.update(description=corrected, version=draft["version"])
                    response = self.client.post("/api/petitions/", data, format="json")
                    self.assertEqual(response.status_code, 200, response.data)
                submitted = self.client.post(url+"submit/", {"confirmed":True, "version":response.data["version"]}, format="json")
                self.assertEqual(submitted.status_code, 200, submitted.data)
                self.assertTrue(run_one())
                case = Petition.objects.get(pk=data["id"])
                steps = case.aiprocessingjob.steps
                self.assertTrue(steps["classification"]["ok"], steps["classification"])
                self.assertTrue(steps["duplicates"]["ok"], steps["duplicates"])
                self.assertEqual(steps["language"]["value"]["text"], data["title"]+"\n"+corrected)
                self.assertEqual(case.status, "UNDER_REVIEW")
            self.assertEqual(Petition.objects.count(), 2)
            self.assertGreater(DuplicateMatch.objects.get().score, 0.99)
            self.assertEqual(self.client.get("/api/feed/").data, [])

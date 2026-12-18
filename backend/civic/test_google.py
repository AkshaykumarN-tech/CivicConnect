from unittest.mock import patch

from django.conf import settings
from django.core.cache import cache
from django.test import override_settings
from google.auth.exceptions import TransportError
from rest_framework.test import APIClient, APITestCase

from .models import AuthorityRequest, CitizenProfile, Department, Notification, User


@override_settings(GOOGLE_CLIENT_ID="test.apps.googleusercontent.com")
class GoogleSessions(APITestCase):
    url = "/api/session/"

    def setUp(self):
        cache.clear()
        self.client = APIClient(enforce_csrf_checks=True)
        verifier = patch("civic.google_identity.verify_oauth2_token")
        self.verify = verifier.start()
        self.addCleanup(verifier.stop)
        self.claims = dict(sub="subject-1", email="resident@example.test", email_verified=True)
        self.verify.return_value = self.claims
        self.challenge()

    def challenge(self):
        self.claims["nonce"] = self.client.get(self.url + "?google=1").data["nonce"]

    def post(self, mode="google", **extra):
        return self.client.post(self.url, dict(mode=mode, credential="fixture", **extra),
                                format="json", HTTP_X_CSRFTOKEN=self.client.cookies["csrftoken"].value)

    def test_create_and_return(self):
        response = self.post()
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data["role"], "citizen")
        self.assertTrue(response.data["google_linked"])
        self.assertNotIn("google_sub", response.data)
        self.assertEqual(self.verify.call_args.kwargs["audience"], settings.GOOGLE_CLIENT_ID)
        user = User.objects.get(google_sub="subject-1")
        self.assertFalse(user.has_usable_password())
        self.assertTrue(CitizenProfile.objects.filter(user=user).exists())
        self.post("logout")
        self.challenge()
        self.assertEqual(self.post().data["id"], user.pk)
        self.assertEqual(User.objects.count(), 1)
        self.post("logout")
        user.is_active = False
        user.save()
        self.challenge()
        self.assertEqual(self.post().status_code, 403)

    def test_no_implicit_link(self):
        user = User.objects.create_user(username="resident", email=self.claims["email"],
                                        password="Local-password!72")
        self.assertEqual(self.post().status_code, 400)
        self.client.force_login(user)
        self.challenge()
        self.assertEqual(self.post("google_link", password="incorrect").status_code, 400)
        self.claims["email"] = "another@example.test"
        self.assertEqual(self.post("google_link", password="Local-password!72").status_code, 400)
        self.claims["email"] = user.email
        self.assertEqual(self.post("google_link", password="Local-password!72").status_code, 200)
        user.refresh_from_db()
        self.assertEqual(user.google_sub, "subject-1")
        self.assertTrue(user.check_password("Local-password!72"))

    def test_authority_needs_approval(self):
        admin = User.objects.create_superuser("admin", "admin@example.test", "Example!78")
        self.assertEqual(self.post("google_authority").status_code, 400)
        self.assertFalse(User.objects.filter(google_sub="subject-1").exists())
        response = self.post("google_authority", full_name="Sample Applicant", office="Central",
                             designation="Engineer", department=Department.objects.get(name="Electricity").pk)
        self.assertEqual(response.data["role"], "citizen")
        self.assertEqual(AuthorityRequest.objects.get().status, "PENDING")
        self.assertTrue(Notification.objects.filter(recipient=admin).exists())
        self.assertEqual(self.client.get("/api/manage/").status_code, 403)

    def test_invalid_credentials(self):
        self.assertEqual(self.client.post(self.url, {"mode":"google"}, format="json").status_code, 403)
        self.verify.assert_not_called()
        self.assertEqual(self.post(role="admin").status_code, 400)
        self.claims["email_verified"] = False
        self.assertEqual(self.post().status_code, 403)
        self.claims["email_verified"] = True
        self.claims["nonce"] = "wrong"
        self.assertEqual(self.post().status_code, 403)
        self.verify.side_effect = ValueError("invalid audience")
        self.assertEqual(self.post().status_code, 403)
        self.verify.side_effect = TransportError("offline")
        self.assertEqual(self.post().status_code, 503)
        self.assertFalse(User.objects.exists())

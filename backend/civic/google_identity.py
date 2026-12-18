from django.conf import settings
from django.core import signing
from django.core.exceptions import ValidationError
from django.core.validators import validate_email
from django.utils.crypto import constant_time_compare, salted_hmac
from google.auth.exceptions import GoogleAuthError, TransportError
from google.auth.transport.requests import Request
from google.oauth2.id_token import verify_oauth2_token
from rest_framework.exceptions import APIException, AuthenticationFailed


class GoogleUnavailable(APIException):
    status_code = 503
    default_detail = "Google sign-in is unavailable. Try again later or use your password."


def challenge(request):
    # Bind the signed challenge to this browser without exposing the CSRF secret.
    secret = request.META["CSRF_COOKIE"]
    return salted_hmac("civic.google", secret, algorithm="sha256").hexdigest()


def configuration(request):
    return dict(client_id=settings.GOOGLE_CLIENT_ID,
                nonce=signing.TimestampSigner(salt="google").sign(challenge(request)))


def verify(request):
    if not settings.GOOGLE_CLIENT_ID:
        raise GoogleUnavailable()
    token = request.data.get("credential")
    invalid = AuthenticationFailed("Google sign-in failed. Refresh the page and try again.")
    if not isinstance(token, str) or not 1 <= len(token) <= 8192:
        raise invalid
    try:
        transport = Request()
        claims = verify_oauth2_token(token, lambda *args, **kw: transport(*args, **{**kw, "timeout": 6}),
                                     audience=settings.GOOGLE_CLIENT_ID)
        subject, email = claims["sub"], claims["email"].strip().lower()
        nonce = signing.TimestampSigner(salt="google").unsign(claims["nonce"], max_age=900)
        if (not constant_time_compare(nonce, challenge(request))
                or claims.get("email_verified") is not True
                or not isinstance(subject, str) or not 1 <= len(subject) <= 255):
            raise invalid
        validate_email(email)
        return subject, email
    except TransportError as exc:
        raise GoogleUnavailable() from exc
    except (GoogleAuthError, ValueError, KeyError, AttributeError, TypeError,
            ValidationError, signing.BadSignature) as exc:
        raise invalid from exc

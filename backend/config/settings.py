import os
from pathlib import Path
from dotenv import load_dotenv

BASE = Path(__file__).resolve().parents[2]
load_dotenv(BASE / ".env")
SECRET_KEY = os.environ["SECRET_KEY"]
if len(SECRET_KEY) < 40:
    raise RuntimeError("Set a random SECRET_KEY of at least 40 characters")
DEBUG = False
ALLOWED_HOSTS = ["localhost","127.0.0.1"]
ROOT_URLCONF = "config.urls"
INSTALLED_APPS = ["django.contrib."+x for x in ("admin","auth","contenttypes","sessions","messages","staticfiles")] + ["rest_framework","civic"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware","civic.middleware.private_responses","django.contrib.sessions.middleware.SessionMiddleware",
 "django.middleware.common.CommonMiddleware","django.middleware.csrf.CsrfViewMiddleware",
 "django.contrib.auth.middleware.AuthenticationMiddleware","django.contrib.messages.middleware.MessageMiddleware",
 "django.middleware.clickjacking.XFrameOptionsMiddleware"]
TEMPLATES = [dict(BACKEND="django.template.backends.django.DjangoTemplates",APP_DIRS=True,
 OPTIONS={"context_processors":["django.template.context_processors.request","django.contrib.auth.context_processors.auth","django.contrib.messages.context_processors.messages"]})]
DATABASES = {"default": dict(ENGINE="django.db.backends.postgresql",NAME="civic",USER="civic",
 PASSWORD=os.getenv("POSTGRES_PASSWORD"),HOST=os.getenv("POSTGRES_HOST","localhost"),CONN_MAX_AGE=30)}
if os.getenv("SQLITE") == "1":
    DATABASES["default"] = dict(ENGINE="django.db.backends.sqlite3",NAME=BASE/"dev.sqlite3")
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "civic.User"
GOOGLE_CLIENT_ID = os.getenv("GOOGLE_CLIENT_ID", "745876551112-7ep30ct2sdb4p3uj7f682e4vkep0js9o.apps.googleusercontent.com").strip()
AUTH_PASSWORD_VALIDATORS = [{"NAME":"django.contrib.auth.password_validation."+x+"Validator"} for x in ("UserAttributeSimilarity","MinimumLength","CommonPassword","NumericPassword")]
SESSION_COOKIE_SECURE = CSRF_COOKIE_SECURE = os.getenv("HTTPS") == "1"
SESSION_COOKIE_AGE = 28800
STATIC_URL = "/static/"
MEDIA_ROOT = BASE/"private"
USE_TZ = True
TIME_ZONE = "UTC"
REST_FRAMEWORK = {
 "DEFAULT_AUTHENTICATION_CLASSES":["rest_framework.authentication.SessionAuthentication"],
 "DEFAULT_PERMISSION_CLASSES":["rest_framework.permissions.IsAuthenticated"],
 "DEFAULT_RENDERER_CLASSES":["rest_framework.renderers.JSONRenderer"],
 "NUM_PROXIES":0,
 "DEFAULT_THROTTLE_CLASSES":["rest_framework.throttling.UserRateThrottle","rest_framework.throttling.AnonRateThrottle"],
 "DEFAULT_THROTTLE_RATES":{"user":"240/min","anon":"40/min","login":"10/min","write":"30/min"},
 "EXCEPTION_HANDLER":"civic.errors.handle",
}

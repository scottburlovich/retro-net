"""RetroNet NOC (Phase 10). Secrets come from /etc/retro-noc/*.env (copied from local/secrets by Ansible), never from git."""
import os
from pathlib import Path

ETC = os.environ.get("RETRO_NOC_ETC", "/etc/retro-noc")

def env(name):
    try:
        lines = open(f"{ETC}/{name}").read().splitlines()
    except FileNotFoundError:
        return {}
    return {k: v.strip().strip('"') for k, v in (l.split("=", 1) for l in lines if "=" in l and not l.startswith("#"))}

NOC, RAD = env("noc.env"), env("radius.env")
BASE_DIR = Path(__file__).resolve().parent.parent
SECRET_KEY = NOC.get("DJANGO_SECRET", "dev-only-not-secret")
DEBUG = False
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "10.99.0.30"]
CSRF_TRUSTED_ORIGINS = ["http://127.0.0.1:8098", "http://localhost:8098"]
INSTALLED_APPS = ["django.contrib.admin", "django.contrib.auth", "django.contrib.contenttypes",
                  "django.contrib.sessions", "django.contrib.messages", "django.contrib.staticfiles", "noc"]
MIDDLEWARE = ["django.middleware.security.SecurityMiddleware", "django.contrib.sessions.middleware.SessionMiddleware",
              "django.middleware.common.CommonMiddleware", "django.middleware.csrf.CsrfViewMiddleware",
              "django.contrib.auth.middleware.AuthenticationMiddleware",
              "django.contrib.messages.middleware.MessageMiddleware",
              "django.middleware.clickjacking.XFrameOptionsMiddleware"]
ROOT_URLCONF = "nocsite.urls"
TEMPLATES = [{"BACKEND": "django.template.backends.django.DjangoTemplates", "DIRS": [BASE_DIR / "templates"],
              "APP_DIRS": True, "OPTIONS": {"context_processors": [
                  "django.template.context_processors.request", "django.contrib.auth.context_processors.auth",
                  "django.contrib.messages.context_processors.messages"]}}]
WSGI_APPLICATION = "nocsite.wsgi.application"
# Phase 5's database: the NOC tables (noc_*) sit next to FreeRADIUS's radcheck/radusergroup/radacct
DATABASES = {"default": {"ENGINE": "django.db.backends.postgresql", "HOST": "10.65.1.54", "NAME": "radius",
                         "USER": "radius", "PASSWORD": RAD.get("DB_PASS", ""), "CONN_MAX_AGE": 60,
                         "OPTIONS": {"connect_timeout": 5}}}
LANGUAGE_CODE, TIME_ZONE, USE_TZ = "en-us", "UTC", True
STATIC_URL = "/static/"
LOGIN_URL, LOGIN_REDIRECT_URL = "/accounts/login/", "/"
DEFAULT_AUTO_FIELD = "django.db.models.AutoField"
# NOC data sources
SNMP_COMMUNITY = NOC.get("SNMP_COMMUNITY", "")
NAS_MGMT = "10.99.0.10"
KICK_SSH = ["ssh", "-i", f"{ETC}/kick_ed25519", "-o", "BatchMode=yes", "-o", "ConnectTimeout=5",
            "-o", f"UserKnownHostsFile={ETC}/known_hosts", f"noc@{NAS_MGMT}"]
SYSLOG_FILE = "/var/log/retro/net.log"
NFDUMP_DIR = "/var/cache/nfdump"
NAGIOS_STATUS = "/var/lib/nagios4/status.dat"

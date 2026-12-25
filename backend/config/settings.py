from pathlib import Path

import environ

BASE_DIR = Path(__file__).resolve().parent.parent

env = environ.Env()
# Real environment variables win over backend/.env.
environ.Env.read_env(BASE_DIR / ".env")

SECRET_KEY = env("SECRET_KEY")
DEBUG = env.bool("DEBUG", default=False)
ALLOWED_HOSTS = env.list("ALLOWED_HOSTS", default=[])
CSRF_TRUSTED_ORIGINS = env.list("CSRF_TRUSTED_ORIGINS", default=[])
# Public site, linked from the admin.
SITE_URL = env("SITE_URL", default="/")
# How the site is named to the inspections, in the petitions and as the sender, and in the admin.
SITE_NAME = env("SITE_NAME", default="Bezbedna gradnja")
SITE_DOMAIN = env("SITE_DOMAIN", default="bezbednagradnja.org")

# Address search for the map, see reports/geocoding.py. The user agent must name the application.
GEOCODER_URL = env("GEOCODER_URL", default="https://nominatim.openstreetmap.org/search")
GEOCODER_USER_AGENT = env("GEOCODER_USER_AGENT", default="building-report-form/1.0")

# For the daily job that prepares petitions, see reports/assistant.py. Without it, that API refuses everything.
ASSISTANT_KEY = env("ASSISTANT_KEY", default="")

# Starts that job at once, for the button "Kreiraj odgovor", see reports/mail.py. Without them, there is no button.
ASSISTANT_FIRE_URL = env("ASSISTANT_FIRE_URL", default="")
ASSISTANT_FIRE_TOKEN = env("ASSISTANT_FIRE_TOKEN", default="")

# For the Cloudflare worker that delivers received emails, see reports/mail.py. Without it, none are accepted.
MAIL_KEY = env("MAIL_KEY", default="")

# Petitions are sent from the admin through Resend, see reports/petition.py. The domain of the sender
# must be verified there. Its address must also receive mail, because the inspections reply to it.
RESEND_API_KEY = env("RESEND_API_KEY", default="")
PETITION_SENDER = env("PETITION_SENDER", default=f"{SITE_NAME} <predstavke@{SITE_DOMAIN}>")
RESEND_MAILER = {
    "BACKEND": "django.core.mail.backends.smtp.EmailBackend",
    "OPTIONS": {
        "host": "smtp.resend.com",
        "port": 587,
        "use_tls": True,
        "username": "resend",
        "password": RESEND_API_KEY,
        "timeout": 20,
    },
}
FILE_MAILER = {
    "BACKEND": "django.core.mail.backends.filebased.EmailBackend",
    "OPTIONS": {"file_path": BASE_DIR / "media" / "emails"},
}
MAILERS = {
    # A development copy must never write to an inspection, so it only saves the petitions, even when it has a key.
    "default": FILE_MAILER if DEBUG else RESEND_MAILER,
    # Trials go only to the address for replies, so a development copy with a key sends them for real.
    "trial": FILE_MAILER if DEBUG and not RESEND_API_KEY else RESEND_MAILER,
}

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "django.contrib.postgres",
    "rest_framework",
    "reports",
    "cases",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.locale.LocaleMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"
# The tests ignore the keys in .env, see config/test_runner.py.
TEST_RUNNER = "config.test_runner.TestRunner"
WSGI_APPLICATION = "config.wsgi.application"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        # Searched before the apps, so templates/admin can override the Django admin.
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

DATABASES = {"default": env.db("DATABASE_URL")}
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": f"django.contrib.auth.password_validation.{name}"}
    for name in (
        "UserAttributeSimilarityValidator",
        "MinimumLengthValidator",
        "CommonPasswordValidator",
        "NumericPasswordValidator",
    )
]

LANGUAGE_CODE = "sr-latn"
LANGUAGES = [("sr-latn", "Srpski")]
TIME_ZONE = "Europe/Belgrade"
USE_TZ = True

STATIC_URL = "static/"
STATICFILES_DIRS = [BASE_DIR / "static"]
# Where collectstatic puts the admin's CSS and JavaScript for the web server.
STATIC_ROOT = env("STATIC_ROOT", default=None)
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    # collectstatic adds a hash of the content to every name, such as admin.9fbb51bb2a44.css, so a changed file
    # gets a new address and Cloudflare never serves an old copy. With DEBUG, the names stay as they are.
    "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.ManifestStaticFilesStorage"},
}

# Photos in reports are evidence and may show people, so there is deliberately no
# MEDIA_URL. They can only be opened through the admin. Photos of cases are public,
# but only through cases/views.py.
MEDIA_ROOT = env("MEDIA_ROOT", default=BASE_DIR / "media")

if not DEBUG:
    # The web server handles HTTPS, see deploy/nginx.conf.
    SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    # Without this, Django only emails errors to ADMINS.
    LOGGING = {
        "version": 1,
        "disable_existing_loggers": False,
        "handlers": {
            "stderr": {"class": "logging.StreamHandler"},
            # Errors also in the admin, under "Podešavanja", see reports/notices.py.
            "notices": {"class": "reports.notices.NoticeHandler", "level": "ERROR"},
        },
        "root": {"handlers": ["stderr", "notices"], "level": "WARNING"},
    }

REST_FRAMEWORK = {
    # The API is anonymous: no sessions, no accounts.
    "DEFAULT_AUTHENTICATION_CLASSES": [],
    "DEFAULT_PERMISSION_CLASSES": ["rest_framework.permissions.AllowAny"],
    "DEFAULT_RENDERER_CLASSES": ["rest_framework.renderers.JSONRenderer"],
    # Throttling keeps IP addresses only in the in-memory cache, never in the database.
    "DEFAULT_THROTTLE_RATES": {
        "reports": env("REPORTS_THROTTLE", default="10/hour"),
        "address-search": env("ADDRESS_SEARCH_THROTTLE", default="60/hour"),
    },
    # Number of reverse proxies in front of the app; needed to throttle per visitor.
    "NUM_PROXIES": env.int("NUM_PROXIES", default=0),
}

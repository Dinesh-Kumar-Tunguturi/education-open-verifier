"""Django settings for applywizz-education-agent."""

from __future__ import annotations

import os
from datetime import timedelta
from pathlib import Path
from urllib.parse import urlparse

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
ROOT_DIR = BASE_DIR.parent
load_dotenv(ROOT_DIR / ".env")
load_dotenv(BASE_DIR / ".env")


def env(key: str, default: str | None = None) -> str | None:
    return os.environ.get(key, default)


def env_bool(key: str, default: bool = False) -> bool:
    raw = env(key)
    if raw is None:
        return default
    return raw.strip().lower() in {"1", "true", "yes", "on"}


def env_list(key: str, default: str = "") -> list[str]:
    raw = env(key, default) or ""
    return [item.strip() for item in raw.split(",") if item.strip()]


SECRET_KEY = env("DJANGO_SECRET_KEY", "dev-insecure-change-me")
DEBUG = env_bool("DJANGO_DEBUG", True)
ALLOWED_HOSTS = env_list("DJANGO_ALLOWED_HOSTS", "localhost,127.0.0.1,api,testserver")

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "corsheaders",
    "rest_framework",
    "rest_framework_simplejwt",
    "drf_spectacular",
    "accounts",
    "crypto",
    "audit.apps.AuditConfig",
    "candidates",
    "discovery",
    "verification",
    "llm",
    "email_outbound",
    "email_inbound",
    "browser_agent",
    "ai_orchestrator",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
    "audit.middleware.RequestAuditMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [],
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

WSGI_APPLICATION = "config.wsgi.application"
ASGI_APPLICATION = "config.asgi.application"

DATABASE_URL = env("DATABASE_URL")
if DATABASE_URL:
    parsed = urlparse(DATABASE_URL)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": parsed.path.lstrip("/") or "eduagent",
            "USER": parsed.username or "",
            "PASSWORD": parsed.password or "",
            "HOST": parsed.hostname or "",
            "PORT": str(parsed.port or 5432),
            "OPTIONS": {},
            "TEST": {
                # Never create test_* databases. Reuse explicitly provisioned DB/schema.
                "NAME": parsed.path.lstrip("/") or "eduagent",
            },
        }
    }
    test_schema = env("TEST_DB_SCHEMA")
    if test_schema:
        DATABASES["default"]["OPTIONS"]["options"] = f"-c search_path={test_schema},public"
else:
    # Local scaffold default — explicitly named, not test_*
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": BASE_DIR / "eduagent_dev.sqlite3",
            "OPTIONS": {"timeout": 30},
            "TEST": {
                "NAME": BASE_DIR / "eduagent_dev.sqlite3",
            },
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator"},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

STATIC_URL = "static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
STORAGES = {
    "default": {"BACKEND": "django.core.files.storage.FileSystemStorage"},
    "staticfiles": {"BACKEND": "whitenoise.storage.CompressedManifestStaticFilesStorage"},
}

MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"
DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"
AUTH_USER_MODEL = "accounts.User"

CORS_ALLOWED_ORIGINS = env_list(
    "DJANGO_CORS_ALLOWED_ORIGINS",
    "http://localhost:5173,http://localhost:5174,http://localhost:3000",
)
CSRF_TRUSTED_ORIGINS = env_list(
    "DJANGO_CSRF_TRUSTED_ORIGINS",
    "http://localhost:5173,http://localhost:5174,https://localhost",
)

# Open local mode: no login/JWT anywhere; PII & evidence stored in plaintext
OPEN_MODE = env_bool("OPEN_MODE", True)
DISABLE_ENCRYPTION = env_bool("DISABLE_ENCRYPTION", True) or OPEN_MODE

REST_FRAMEWORK = {
    # OPEN_MODE (default): entire API is public — no login/JWT required
    "DEFAULT_AUTHENTICATION_CLASSES": () if OPEN_MODE else (
        "rest_framework_simplejwt.authentication.JWTAuthentication",
        "rest_framework.authentication.SessionAuthentication",
    ),
    "DEFAULT_PERMISSION_CLASSES": (
        "rest_framework.permissions.AllowAny",
    ) if OPEN_MODE else (
        "rest_framework.permissions.IsAuthenticated",
    ),
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    "DEFAULT_THROTTLE_CLASSES": [] if OPEN_MODE else [
        "rest_framework.throttling.AnonRateThrottle",
        "rest_framework.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "1000/min",
        "user": env("API_RATE_LIMIT", "120/m").replace("/m", "/min"),
    },
}

SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(minutes=int(env("SIMPLE_JWT_ACCESS_MINUTES", "60"))),
    "REFRESH_TOKEN_LIFETIME": timedelta(days=int(env("SIMPLE_JWT_REFRESH_DAYS", "7"))),
    "ROTATE_REFRESH_TOKENS": True,
    "BLACKLIST_AFTER_ROTATION": False,
}

SPECTACULAR_SETTINGS = {
    "TITLE": "ApplyWizz Education Verification API",
    "DESCRIPTION": "Standalone education verification agent API (optional ApplyWizz integration).",
    "VERSION": "1.0.0",
}

REDIS_URL = env("REDIS_URL", "redis://localhost:6379/0")
CELERY_BROKER_URL = env("CELERY_BROKER_URL", REDIS_URL)
CELERY_RESULT_BACKEND = env("CELERY_RESULT_BACKEND", env("REDIS_URL", "redis://localhost:6379/1"))
CELERY_TASK_ALWAYS_EAGER = env_bool("CELERY_TASK_ALWAYS_EAGER", True)
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"

# Encryption (ignored when DISABLE_ENCRYPTION/OPEN_MODE)
ENCRYPTION_MASTER_KEY = env("ENCRYPTION_MASTER_KEY", "")
ENCRYPTION_KEY_ID = env("ENCRYPTION_KEY_ID", "kek-v1")
PII_RETENTION_DAYS = int(env("PII_RETENTION_DAYS", "365"))
EVIDENCE_RETENTION_DAYS = int(env("EVIDENCE_RETENTION_DAYS", "730"))
AUDIT_RETENTION_DAYS = int(env("AUDIT_RETENTION_DAYS", "2555"))

# LLM
LLM_PROVIDER = env("LLM_PROVIDER", "fake")
LLM_MODEL = env("LLM_MODEL", "gpt-4o-mini")
LLM_API_BASE_URL = env("LLM_API_BASE_URL", "")
LLM_API_KEY = env("LLM_API_KEY", "")
LLM_TIMEOUT_SECONDS = int(env("LLM_TIMEOUT_SECONDS", "60"))
LLM_MAX_RETRIES = int(env("LLM_MAX_RETRIES", "3"))

# Browser
ALLOW_LIVE_PORTAL = env_bool("ALLOW_LIVE_PORTAL", False)
BROWSER_DOMAIN_ALLOWLIST = env_list("BROWSER_DOMAIN_ALLOWLIST", "single36.brinkster.com")
BROWSER_MAX_NAVIGATION_DEPTH = int(env("BROWSER_MAX_NAVIGATION_DEPTH", "20"))
BROWSER_MAX_EXECUTION_SECONDS = int(env("BROWSER_MAX_EXECUTION_SECONDS", "180"))
BROWSER_MAX_CONCURRENCY = int(env("BROWSER_MAX_CONCURRENCY", "2"))
BROWSER_HEADLESS = True  # Hard requirement — never headed
PORTAL_TERMS_CONFIRMED = env_bool("PORTAL_TERMS_CONFIRMED", False)
# Fixture mode: real Chromium against local 127.0.0.1 fixture server only.
# Mutually exclusive with live portal; does not allow RFC1918 LAN hosts.
BROWSER_FIXTURE_MODE = env_bool("BROWSER_FIXTURE_MODE", False)

# Evidence
EVIDENCE_STORAGE_BACKEND = env("EVIDENCE_STORAGE_BACKEND", "local")
EVIDENCE_LOCAL_PATH = env("EVIDENCE_LOCAL_PATH", str(ROOT_DIR / "data" / "evidence"))

# Email
EMAIL_OUTBOUND_BACKEND = env("EMAIL_OUTBOUND_BACKEND", "mock")
EMAIL_INBOUND_BACKEND = env("EMAIL_INBOUND_BACKEND", "mock")
EMAIL_FROM_ADDRESS = env("EMAIL_FROM_ADDRESS", "noreply@example.com")
EMAIL_SMTP_HOST = env("EMAIL_SMTP_HOST", "")
EMAIL_SMTP_PORT = int(env("EMAIL_SMTP_PORT", "587"))
EMAIL_SMTP_USER = env("EMAIL_SMTP_USER", "")
EMAIL_SMTP_PASSWORD = env("EMAIL_SMTP_PASSWORD", "")
EMAIL_SMTP_USE_TLS = env_bool("EMAIL_SMTP_USE_TLS", True)
EMAIL_IMAP_HOST = env("EMAIL_IMAP_HOST", "")
EMAIL_IMAP_PORT = int(env("EMAIL_IMAP_PORT", "993"))
EMAIL_IMAP_USER = env("EMAIL_IMAP_USER", "")
EMAIL_IMAP_PASSWORD = env("EMAIL_IMAP_PASSWORD", "")
EMAIL_INBOUND_WEBHOOK_SECRET = env("EMAIL_INBOUND_WEBHOOK_SECRET", "")

LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "safe": {
            "format": "%(asctime)s %(levelname)s [%(name)s] %(message)s",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "safe",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        # Never log raw candidate PII — application code must redact.
        "candidates": {"level": "INFO", "propagate": True},
        "verification": {"level": "INFO", "propagate": True},
    },
}

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_BROWSER_XSS_FILTER = True
X_FRAME_OPTIONS = "DENY"

import os
from pathlib import Path
from urllib.parse import urlparse, unquote

BASE_DIR = Path(__file__).resolve().parent.parent

SECRET_KEY = os.getenv("SECRET_KEY", "django-insecure-dev-key-for-testing-only")

# APP_ENV=production turns on the hard guards below (secure cookies/HSTS,
# DEBUG and SECRET_KEY assertions). Coolify/local dev leave it unset.
APP_ENV = os.getenv("APP_ENV", "development").strip().lower()
IS_PRODUCTION = APP_ENV == "production"

# Admin URL prefix, read from env so it is not discoverable from source
# alone (global_test.md #3). Default keeps existing /admin/ links working.
ADMIN_PATH = os.getenv("ADMIN_PATH", "admin").strip("/") or "admin"

# Maintenance mode (global_test.md #8): off | readonly | down, from env.
# Staff (is_staff) always pass; see apps.core.middleware.MaintenanceMode.
MAINTENANCE_MODE = os.getenv("MAINTENANCE_MODE", "off").strip().lower()

# Daily outbound-mail hard-stop (global_test.md #1). 0 = no cap.
MAIL_DAILY_CAP = int(os.getenv("MAIL_DAILY_CAP", "500"))
# Reject sign-up/contact addresses whose domain has no MX/A (set false
# only for offline dev; tests bypass via pytest detection in the helper).
EMAIL_DELIVERABLE_CHECK = os.getenv("EMAIL_DELIVERABLE_CHECK", "true").strip().lower() in ("true", "1", "yes")

# AI assistant daily cap per user (global_test.md #1). 0 = no cap.
ASSISTANT_DAILY_CAP_PER_USER = int(os.getenv("ASSISTANT_DAILY_CAP_PER_USER", "200"))

# Sign-up is invite-only. Comma-separated codes from the environment; with
# none set, nobody can create an account through the sign-up form.
ASSISTANT_PROVIDER = os.getenv("ASSISTANT_PROVIDER", "standin").strip()
ASSISTANT_MINIMAX_API_KEY = os.getenv("ASSISTANT_MINIMAX_API_KEY", "")
ASSISTANT_MINIMAX_BASE_URL = os.getenv("ASSISTANT_MINIMAX_BASE_URL", "https://api.minimax.io/anthropic/v1")
ASSISTANT_MINIMAX_MODEL = os.getenv("ASSISTANT_MINIMAX_MODEL", "MiniMax-M3")
ASSISTANT_TEST_ONLY = os.getenv("ASSISTANT_TEST_ONLY", "false").strip().lower() in ("true", "1", "yes")
ASSISTANT_DPA_SIGNED = os.getenv("ASSISTANT_DPA_SIGNED", "false").strip().lower() in ("true", "1", "yes")

SIGNUP_INVITE_CODES = [c.strip() for c in os.getenv("SIGNUP_INVITE_CODES", "").split(",") if c.strip()]
# Open sign-up by default. Set SIGNUP_INVITE_REQUIRED=true to ask for a code.
SIGNUP_INVITE_REQUIRED = os.getenv("SIGNUP_INVITE_REQUIRED", "false").strip().lower() in ("true", "1", "yes")

DEBUG = os.getenv("DEBUG", "False") == "True"

if IS_PRODUCTION and DEBUG:
    raise RuntimeError("DEBUG must be false when APP_ENV=production (global_test.md #2).")
if IS_PRODUCTION and SECRET_KEY == "django-insecure-dev-key-for-testing-only":
    raise RuntimeError("SECRET_KEY must be set from the environment when APP_ENV=production.")

SECURE_PROXY_SSL_HEADER = ("HTTP_X_FORWARDED_PROTO", "https")
CSRF_TRUSTED_ORIGINS = [
    origin.strip()
    for origin in os.getenv(
        "CSRF_TRUSTED_ORIGINS", "https://app.beautybookedup.co.uk"
    ).split(",")
    if origin.strip()
]

ALLOWED_HOSTS = [
    host.strip()
    for host in os.getenv("ALLOWED_HOSTS", "localhost,127.0.0.1").split(",")
    if host.strip()
]
for local_host in ("localhost", "127.0.0.1", "::1"):
    if local_host not in ALLOWED_HOSTS:
        ALLOWED_HOSTS.append(local_host)

INSTALLED_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
    "rest_framework",
    "corsheaders",
    "apps.tenants",
    "apps.core",
    "apps.frontend",
    "apps.salon",
    "apps.payments",
    "apps.reporting",
    "apps.assistant",
]

MIDDLEWARE = [
    "django.middleware.security.SecurityMiddleware",
    "apps.core.middleware.MaintenanceMode",
    "whitenoise.middleware.WhiteNoiseMiddleware",
    "corsheaders.middleware.CorsMiddleware",
    "django.contrib.sessions.middleware.SessionMiddleware",
    "django.middleware.common.CommonMiddleware",
    "django.middleware.csrf.CsrfViewMiddleware",
    "django.contrib.auth.middleware.AuthenticationMiddleware",
    "django.contrib.messages.middleware.MessageMiddleware",
    "django.middleware.clickjacking.XFrameOptionsMiddleware",
]

ROOT_URLCONF = "config.urls"

TEMPLATES = [
    {
        "BACKEND": "django.template.backends.django.DjangoTemplates",
        "DIRS": [os.path.join(BASE_DIR, "templates")],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
                "apps.payments.context_processors.access_status",
                "apps.frontend.context_processors.analytics",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# Database: Coolify injects DATABASE_URL; compose uses DB_* variables; dev uses SQLite
database_url = os.getenv("DATABASE_URL")
if database_url:
    parsed = urlparse(database_url)
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": unquote(parsed.path.lstrip("/")),
            "USER": unquote(parsed.username or ""),
            "PASSWORD": unquote(parsed.password or ""),
            "HOST": parsed.hostname or "localhost",
            "PORT": str(parsed.port or "5432"),
            "CONN_MAX_AGE": 600,
        }
    }
elif os.getenv("DB_HOST"):
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.postgresql",
            "NAME": os.getenv("DB_NAME", "salon_bookkeeping"),
            "USER": os.getenv("DB_USER", "postgres"),
            "PASSWORD": os.getenv("DB_PASSWORD", ""),
            "HOST": os.getenv("DB_HOST", "localhost"),
            "PORT": os.getenv("DB_PORT", "5432"),
            "CONN_MAX_AGE": 600,
        }
    }
else:
    # Development: SQLite
    DATABASES = {
        "default": {
            "ENGINE": "django.db.backends.sqlite3",
            "NAME": os.path.join(BASE_DIR, "db.sqlite3"),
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
USE_TZ = False  # Disabled for MVP

STATIC_URL = "/static/"
STATIC_ROOT = os.path.join(BASE_DIR, "staticfiles")
STATICFILES_DIRS = [os.path.join(BASE_DIR, "static")]

MEDIA_URL = "/media/"
MEDIA_ROOT = os.path.join(BASE_DIR, "media")

# Receipts: MinIO (S3-compatible) on our own VPS when a bucket is configured.
# Otherwise files stay on local disk, which is fine for development and tests.
RECEIPT_S3_BUCKET = os.getenv("RECEIPT_S3_BUCKET", "").strip()
if RECEIPT_S3_BUCKET:
    STORAGES = {
        "default": {
            "BACKEND": "storages.backends.s3.S3Storage",
            "OPTIONS": {
                "bucket_name": RECEIPT_S3_BUCKET,
                "endpoint_url": os.getenv("MINIO_ENDPOINT", ""),
                "access_key": os.getenv("MINIO_ACCESS_KEY", ""),
                "secret_key": os.getenv("MINIO_SECRET_KEY", ""),
                "region_name": os.getenv("MINIO_REGION", "us-east-1"),
                "addressing_style": "path",
                "signature_version": "s3v4",
                "querystring_auth": False,  # receipts are only served through the app's login check
                "file_overwrite": False,
                "default_acl": None,
                "object_parameters": {},
            },
        },
        "staticfiles": {"BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage"},
    }

# Cache: Redis when REDIS_URL is set, otherwise in memory (per process).
REDIS_URL = os.getenv("REDIS_URL", "").strip()
if REDIS_URL:
    CACHES = {
        "default": {
            "BACKEND": "django.core.cache.backends.redis.RedisCache",
            "LOCATION": REDIS_URL,
        }
    }

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# DRF Settings
REST_FRAMEWORK = {
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework.authentication.SessionAuthentication",
    ],
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
}

# CORS
CORS_ALLOWED_ORIGINS = [
    "http://localhost:3000",
    "http://localhost:8000",
]

# Stripe
STRIPE_SECRET_KEY = os.getenv("STRIPE_SECRET_KEY", "sk_test_")
STRIPE_PUBLISHABLE_KEY = os.getenv("STRIPE_PUBLISHABLE_KEY", "pk_test_")
STRIPE_WEBHOOK_SECRET = os.getenv("STRIPE_WEBHOOK_SECRET", "whsec_")
# Ids of the monthly £31.50 product and price in Stripe. These are not secret.
STRIPE_PRODUCT_ID = os.getenv("STRIPE_PRODUCT_ID", "prod_not_set")
STRIPE_PRICE_ID = os.getenv("STRIPE_PRICE_ID", "price_not_set")

# Production security settings (behind Coolify/Traefik, HTTPS terminated
# at the proxy — see SECURE_PROXY_SSL_HEADER above).
if IS_PRODUCTION:
    SECURE_SSL_REDIRECT = True
    SESSION_COOKIE_SECURE = True
    CSRF_COOKIE_SECURE = True
    SECURE_HSTS_SECONDS = 31536000
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_CONTENT_TYPE_NOSNIFF = True
    X_FRAME_OPTIONS = "SAMEORIGIN"

# Sentry (global_test.md #5): initialised only when SENTRY_DSN is set;
# server errors are already logged to the console (Coolify) regardless.
SENTRY_DSN = os.getenv("SENTRY_DSN", "").strip()
if SENTRY_DSN:
    try:
        import sentry_sdk

        sentry_sdk.init(
            dsn=SENTRY_DSN,
            environment=APP_ENV,
            traces_sample_rate=0.0,
            send_default_pii=False,
        )
    except ImportError:  # pragma: no cover - dependency in requirements.txt
        pass

# Django Authentication
LOGIN_URL = "login"
LOGIN_REDIRECT_URL = "frontend:dashboard"

# Email: console backend unless an SMTP host is configured in the environment.
EMAIL_HOST = os.getenv("EMAIL_HOST", "")
if EMAIL_HOST:
    EMAIL_BACKEND = "django.core.mail.backends.smtp.EmailBackend"
    EMAIL_PORT = int(os.getenv("EMAIL_PORT", "587"))
    EMAIL_HOST_USER = os.getenv("EMAIL_HOST_USER", "")
    EMAIL_HOST_PASSWORD = os.getenv("EMAIL_HOST_PASSWORD", "")
    # Port 465 uses SSL from the first byte; port 587 uses STARTTLS (EMAIL_USE_TLS).
    EMAIL_USE_SSL = os.getenv("EMAIL_USE_SSL", "False").strip().lower() in ("true", "1", "yes")
    EMAIL_USE_TLS = os.getenv("EMAIL_USE_TLS", "True").strip().lower() in ("true", "1", "yes")
    if EMAIL_USE_SSL:
        EMAIL_USE_TLS = False
else:
    EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"
DEFAULT_FROM_EMAIL = os.getenv(
    "DEFAULT_FROM_EMAIL", "Beauty Booked Up <noreply@beautybookedup.co.uk>"
)

# Print server errors (with their tracebacks) to the container log, so they show in Coolify.
LOGGING = {
    'version': 1,
    'disable_existing_loggers': False,
    'handlers': {'console': {'class': 'logging.StreamHandler'}},
    'root': {'handlers': ['console'], 'level': 'WARNING'},
    'loggers': {
        'django.request': {'handlers': ['console'], 'level': 'ERROR', 'propagate': False},
    },
}

# Encrypts salons' calendar feed links. Generate with: python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
CALENDAR_ENCRYPTION_KEY = os.getenv("CALENDAR_ENCRYPTION_KEY", "").strip()


# Google Tag Manager container ID (e.g. GTM-XXXXXXX). Leave empty to turn tracking off.
# The container only loads after a visitor clicks Accept on the cookie banner.
GTM_CONTAINER_ID = os.getenv("GTM_CONTAINER_ID", "").strip()

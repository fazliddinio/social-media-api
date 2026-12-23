"""
Base settings for Social Media API.
Shared across all environments (development, production).

Key decisions documented inline.
"""

import os
from datetime import timedelta
from pathlib import Path

from decouple import Csv, config

# ─────────────────────────────────────────────────────
# PATH CONFIGURATION
# ─────────────────────────────────────────────────────
# BASE_DIR points to the project root (where manage.py lives)
BASE_DIR = Path(__file__).resolve().parent.parent.parent

# ─────────────────────────────────────────────────────
# SECURITY
# ─────────────────────────────────────────────────────
SECRET_KEY = config("SECRET_KEY", default="insecure-dev-key-change-me")
DEBUG = config("DEBUG", default=False, cast=bool)
ALLOWED_HOSTS = config("ALLOWED_HOSTS", default="localhost,127.0.0.1", cast=Csv())

# ─────────────────────────────────────────────────────
# APPLICATION DEFINITION
# ─────────────────────────────────────────────────────
DJANGO_APPS = [
    "django.contrib.admin",
    "django.contrib.auth",
    "django.contrib.contenttypes",
    "django.contrib.sessions",
    "django.contrib.messages",
    "django.contrib.staticfiles",
]

THIRD_PARTY_APPS = [
    "rest_framework",
    "rest_framework_simplejwt",
    "rest_framework_simplejwt.token_blacklist",  # For JWT token blacklisting on logout
    "django_filters",
    "drf_spectacular",
    "corsheaders",
    "storages",
    "django_celery_beat",
]

LOCAL_APPS = [
    "apps.users",
    "apps.posts",
    "apps.comments",
    "apps.likes",
    "apps.follows",
    "apps.feed",
    "apps.notifications",
    "apps.analytics",
    "apps.core",
]

INSTALLED_APPS = DJANGO_APPS + THIRD_PARTY_APPS + LOCAL_APPS

# ─────────────────────────────────────────────────────
# MIDDLEWARE
# WHY this order matters: CorsMiddleware must come before
# CommonMiddleware to handle preflight requests properly.
# ─────────────────────────────────────────────────────
MIDDLEWARE = [
    "corsheaders.middleware.CorsMiddleware",           # CORS: must be first
    "django.middleware.security.SecurityMiddleware",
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
        "DIRS": [BASE_DIR / "templates"],
        "APP_DIRS": True,
        "OPTIONS": {
            "context_processors": [
                "django.template.context_processors.debug",
                "django.template.context_processors.request",
                "django.contrib.auth.context_processors.auth",
                "django.contrib.messages.context_processors.messages",
            ],
        },
    },
]

WSGI_APPLICATION = "config.wsgi.application"

# ─────────────────────────────────────────────────────
# DATABASE — PostgreSQL
# WHY PostgreSQL: Supports full-text search, JSONB, window
# functions, and array fields natively. Required for the
# analytics and search features of this API.
# ─────────────────────────────────────────────────────
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.postgresql",
        "NAME": config("DB_NAME", default="social_media_db"),
        "USER": config("DB_USER", default="social_user"),
        "PASSWORD": config("DB_PASSWORD", default="social_pass"),
        "HOST": config("DB_HOST", default="localhost"),
        "PORT": config("DB_PORT", default="5432"),
        "OPTIONS": {
            "connect_timeout": 10,
        },
    }
}

# ─────────────────────────────────────────────────────
# CUSTOM USER MODEL
# WHY: Must be set BEFORE first migration. Django's default
# User model uses integer PKs and lacks fields we need.
# Our CustomUser uses UUID PKs and email-based auth.
# ─────────────────────────────────────────────────────
AUTH_USER_MODEL = "users.CustomUser"

# ─────────────────────────────────────────────────────
# PASSWORD VALIDATION
# ─────────────────────────────────────────────────────
AUTH_PASSWORD_VALIDATORS = [
    {"NAME": "django.contrib.auth.password_validation.UserAttributeSimilarityValidator"},
    {"NAME": "django.contrib.auth.password_validation.MinimumLengthValidator", "OPTIONS": {"min_length": 8}},
    {"NAME": "django.contrib.auth.password_validation.CommonPasswordValidator"},
    {"NAME": "django.contrib.auth.password_validation.NumericPasswordValidator"},
]

# ─────────────────────────────────────────────────────
# INTERNATIONALIZATION
# ─────────────────────────────────────────────────────
LANGUAGE_CODE = "en-us"
TIME_ZONE = "UTC"
USE_I18N = True
USE_TZ = True

# ─────────────────────────────────────────────────────
# STATIC & MEDIA FILES
# ─────────────────────────────────────────────────────
STATIC_URL = "/static/"
STATIC_ROOT = BASE_DIR / "staticfiles"
MEDIA_URL = "/media/"
MEDIA_ROOT = BASE_DIR / "media"

DEFAULT_AUTO_FIELD = "django.db.models.BigAutoField"

# ─────────────────────────────────────────────────────
# DJANGO REST FRAMEWORK
# Central configuration hub for ALL API behaviour.
# Each setting is documented with WHY it was chosen.
# ─────────────────────────────────────────────────────
REST_FRAMEWORK = {
    # Authentication: JWT by default. Session auth kept for browsable API in dev.
    "DEFAULT_AUTHENTICATION_CLASSES": [
        "rest_framework_simplejwt.authentication.JWTAuthentication",
    ],
    # Permissions: default to requiring auth. Individual views override as needed.
    "DEFAULT_PERMISSION_CLASSES": [
        "rest_framework.permissions.IsAuthenticated",
    ],
    # Custom renderer wraps ALL responses in a consistent envelope
    "DEFAULT_RENDERER_CLASSES": [
        "common.renderers.ApiRenderer",
    ],
    # Custom exception handler for consistent error format
    "EXCEPTION_HANDLER": "common.exceptions.custom_exception_handler",
    # Pagination: default page size, can be overridden per-view
    "DEFAULT_PAGINATION_CLASS": "common.pagination.StandardPagination",
    "PAGE_SIZE": 20,
    # Filtering
    "DEFAULT_FILTER_BACKENDS": [
        "django_filters.rest_framework.DjangoFilterBackend",
        "rest_framework.filters.SearchFilter",
        "rest_framework.filters.OrderingFilter",
    ],
    # Throttling (rate limiting) — Redis-backed
    "DEFAULT_THROTTLE_CLASSES": [
        "common.throttling.AnonRateThrottle",
        "common.throttling.UserRateThrottle",
    ],
    "DEFAULT_THROTTLE_RATES": {
        "anon": "100/hour",
        "user": "1000/hour",
        "burst": "60/min",
        "post_create": "10/hour",
        "login": "5/15min",
        "like": "100/hour",
        "follow": "50/hour",
    },
    # Versioning: URL path versioning (/api/v1/, /api/v2/)
    "DEFAULT_VERSIONING_CLASS": "rest_framework.versioning.URLPathVersioning",
    "DEFAULT_VERSION": "v1",
    "ALLOWED_VERSIONS": ["v1", "v2"],
    # Schema generation for docs
    "DEFAULT_SCHEMA_CLASS": "drf_spectacular.openapi.AutoSchema",
    # Date/time format
    "DATETIME_FORMAT": "%Y-%m-%dT%H:%M:%SZ",
}

# ─────────────────────────────────────────────────────
# SIMPLE JWT CONFIGURATION
# WHY these TTLs: Short access tokens (15min) limit damage if
# stolen. Refresh tokens (7 days) balance security with UX.
# Token rotation ensures refresh tokens are single-use.
# ─────────────────────────────────────────────────────
SIMPLE_JWT = {
    "ACCESS_TOKEN_LIFETIME": timedelta(
        minutes=config("JWT_ACCESS_TOKEN_LIFETIME_MINUTES", default=15, cast=int)
    ),
    "REFRESH_TOKEN_LIFETIME": timedelta(
        days=config("JWT_REFRESH_TOKEN_LIFETIME_DAYS", default=7, cast=int)
    ),
    "ROTATE_REFRESH_TOKENS": True,          # Issue new refresh token on each refresh
    "BLACKLIST_AFTER_ROTATION": True,        # Blacklist old refresh token after rotation
    "UPDATE_LAST_LOGIN": True,               # Update User.last_login on token obtain
    "AUTH_HEADER_TYPES": ("Bearer",),
    "AUTH_HEADER_NAME": "HTTP_AUTHORIZATION",
    "USER_ID_FIELD": "id",
    "USER_ID_CLAIM": "user_id",
    # Custom token claims — we add username and email to the payload
    "TOKEN_OBTAIN_SERIALIZER": "apps.users.serializers.CustomTokenObtainPairSerializer",
}

# ─────────────────────────────────────────────────────
# REDIS CACHE
# WHY Redis: Sub-millisecond reads, supports atomic
# operations (INCR/DECR for counters), sorted sets for
# feeds, and serves as Celery's message broker.
# ─────────────────────────────────────────────────────
REDIS_URL = config("REDIS_URL", default="redis://localhost:6379/0")

CACHES = {
    "default": {
        "BACKEND": "django_redis.cache.RedisCache",
        "LOCATION": REDIS_URL,
        "OPTIONS": {
            "CLIENT_CLASS": "django_redis.client.DefaultClient",
            "SERIALIZER": "django_redis.serializers.json.JSONSerializer",
            "SOCKET_CONNECT_TIMEOUT": 5,
            "SOCKET_TIMEOUT": 5,
            "RETRY_ON_TIMEOUT": True,
        },
        "KEY_PREFIX": "social",
        "TIMEOUT": 300,  # Default 5 minute TTL
    }
}

# ─────────────────────────────────────────────────────
# CELERY — Async Task Queue
# WHY Celery: Offloads slow operations (email sending, media
# processing, feed fan-out) so API responses stay fast.
# ─────────────────────────────────────────────────────
CELERY_BROKER_URL = config("CELERY_BROKER_URL", default="redis://localhost:6379/1")
CELERY_RESULT_BACKEND = config("CELERY_RESULT_BACKEND", default="redis://localhost:6379/2")
CELERY_ACCEPT_CONTENT = ["json"]
CELERY_TASK_SERIALIZER = "json"
CELERY_RESULT_SERIALIZER = "json"
CELERY_TIMEZONE = "UTC"
CELERY_TASK_TRACK_STARTED = True
CELERY_TASK_TIME_LIMIT = 300  # 5 minute hard limit per task
CELERY_TASK_SOFT_TIME_LIMIT = 240  # 4 minute soft limit (raises SoftTimeLimitExceeded)

# Celery Beat schedule — periodic tasks
CELERY_BEAT_SCHEDULE = {
    "send-daily-digests": {
        "task": "apps.notifications.tasks.send_daily_digest_emails",
        "schedule": timedelta(hours=24),   # Daily at a fixed time (configured in Celery)
    },
    "cleanup-expired-tokens": {
        "task": "apps.users.tasks.cleanup_expired_tokens",
        "schedule": timedelta(hours=1),
    },
    "compute-trending-hashtags": {
        "task": "apps.analytics.tasks.compute_trending_hashtags",
        "schedule": timedelta(minutes=15),
    },
    "delete-old-soft-deleted-posts": {
        "task": "apps.posts.tasks.delete_old_soft_deleted_posts",
        "schedule": timedelta(hours=24),
    },
}

# ─────────────────────────────────────────────────────
# CORS CONFIGURATION
# WHY: Frontend and API are on different origins in production.
# ─────────────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = False
CORS_ALLOWED_ORIGINS = config(
    "CORS_ALLOWED_ORIGINS",
    default="http://localhost:3000,http://127.0.0.1:3000",
    cast=Csv(),
)
CORS_ALLOW_CREDENTIALS = True

# ─────────────────────────────────────────────────────
# DRF-SPECTACULAR (OpenAPI/Swagger docs)
# ─────────────────────────────────────────────────────
SPECTACULAR_SETTINGS = {
    "TITLE": "Social Media API",
    "DESCRIPTION": "A comprehensive Twitter/Instagram hybrid clone REST API",
    "VERSION": "1.0.0",
    "SERVE_INCLUDE_SCHEMA": False,
    "COMPONENT_SPLIT_REQUEST": True,
    "TAGS": [
        {"name": "Auth", "description": "Authentication & token management"},
        {"name": "Users", "description": "User profiles & account management"},
        {"name": "Posts", "description": "Create, read, update, delete posts"},
        {"name": "Comments", "description": "Post comments & replies"},
        {"name": "Likes", "description": "Like/unlike posts and comments"},
        {"name": "Follows", "description": "Follow system & friend suggestions"},
        {"name": "Feed", "description": "Personalized & explore feeds"},
        {"name": "Notifications", "description": "User notifications"},
        {"name": "Analytics", "description": "User & post analytics"},
    ],
}

# ─────────────────────────────────────────────────────
# AWS S3 / MEDIA STORAGE
# WHY django-storages: Handles S3 upload/download transparently.
# In development, we fall back to local filesystem storage.
# ─────────────────────────────────────────────────────
USE_S3 = config("USE_S3", default=False, cast=bool)

if USE_S3:
    AWS_ACCESS_KEY_ID = config("AWS_ACCESS_KEY_ID")
    AWS_SECRET_ACCESS_KEY = config("AWS_SECRET_ACCESS_KEY")
    AWS_STORAGE_BUCKET_NAME = config("AWS_STORAGE_BUCKET_NAME")
    AWS_S3_REGION_NAME = config("AWS_S3_REGION_NAME", default="us-east-1")
    AWS_S3_FILE_OVERWRITE = False
    AWS_DEFAULT_ACL = None
    AWS_S3_CUSTOM_DOMAIN = f"{AWS_STORAGE_BUCKET_NAME}.s3.amazonaws.com"
    AWS_S3_OBJECT_PARAMETERS = {
        "CacheControl": "max-age=86400",  # 1 day browser cache
    }
    DEFAULT_FILE_STORAGE = "storages.backends.s3boto3.S3Boto3Storage"

# ─────────────────────────────────────────────────────
# EMAIL
# ─────────────────────────────────────────────────────
EMAIL_BACKEND = config("EMAIL_BACKEND", default="django.core.mail.backends.console.EmailBackend")
EMAIL_HOST = config("EMAIL_HOST", default="smtp.gmail.com")
EMAIL_PORT = config("EMAIL_PORT", default=587, cast=int)
EMAIL_USE_TLS = config("EMAIL_USE_TLS", default=True, cast=bool)
EMAIL_HOST_USER = config("EMAIL_HOST_USER", default="")
EMAIL_HOST_PASSWORD = config("EMAIL_HOST_PASSWORD", default="")
DEFAULT_FROM_EMAIL = config("DEFAULT_FROM_EMAIL", default="noreply@socialmedia.com")

FRONTEND_URL = config("FRONTEND_URL", default="http://localhost:3000")

# ─────────────────────────────────────────────────────
# LOGGING
# ─────────────────────────────────────────────────────
LOGGING = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {
        "verbose": {
            "format": "{levelname} {asctime} {module} {process:d} {thread:d} {message}",
            "style": "{",
        },
        "simple": {
            "format": "{levelname} {message}",
            "style": "{",
        },
    },
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "verbose",
        },
    },
    "root": {
        "handlers": ["console"],
        "level": "INFO",
    },
    "loggers": {
        "django": {
            "handlers": ["console"],
            "level": "INFO",
            "propagate": False,
        },
        "apps": {
            "handlers": ["console"],
            "level": "DEBUG",
            "propagate": False,
        },
    },
}

"""
Development settings — extends base.py.
Enables debug toolbar, console email, verbose logging.
"""

from .base import *  # noqa: F401,F403

DEBUG = True

# ── SQLite for local development (no PostgreSQL needed) ──
DATABASES = {  # noqa: F405
    "default": {
        "ENGINE": "django.db.backends.sqlite3",
        "NAME": BASE_DIR / "db.sqlite3",  # noqa: F405
    }
}

# ── Dummy cache (no Redis needed locally) ──
CACHES = {  # noqa: F405
    "default": {
        "BACKEND": "django.core.cache.backends.locmem.LocMemCache",
    }
}

# ── Celery: run tasks synchronously in dev ──
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True

# Add debug toolbar — only in development
INSTALLED_APPS += ["debug_toolbar", "django_extensions"]  # noqa: F405

MIDDLEWARE.insert(0, "debug_toolbar.middleware.DebugToolbarMiddleware")  # noqa: F405

# Debug toolbar shows for these IPs
INTERNAL_IPS = ["127.0.0.1", "localhost"]

# Allow browsable API in development
REST_FRAMEWORK["DEFAULT_RENDERER_CLASSES"] = [  # noqa: F405
    "common.renderers.ApiRenderer",
    "rest_framework.renderers.BrowsableAPIRenderer",
]

# Console email backend — prints emails to stdout instead of sending
EMAIL_BACKEND = "django.core.mail.backends.console.EmailBackend"

# CORS: allow all origins in development
CORS_ALLOW_ALL_ORIGINS = True

# More verbose logging in development
LOGGING["loggers"]["django.db.backends"] = {  # noqa: F405
    "handlers": ["console"],
    "level": "WARNING",  # Set to DEBUG to see all SQL queries
    "propagate": False,
}

"""
Production settings — extends base.py.
Stricter security, real email, S3 storage, Sentry.
"""

from .base import *  # noqa: F401,F403

DEBUG = False

# ── SECURITY ─────────────────────────────────────────
# WHY all of these: Defense-in-depth. Each setting mitigates
# a specific attack vector (XSS, CSRF, clickjacking, etc.)
SECURE_BROWSER_XSS_FILTER = True
SECURE_CONTENT_TYPE_NOSNIFF = True
SECURE_SSL_REDIRECT = True
SESSION_COOKIE_SECURE = True
CSRF_COOKIE_SECURE = True
SECURE_HSTS_SECONDS = 31536000          # 1 year HSTS
SECURE_HSTS_INCLUDE_SUBDOMAINS = True
SECURE_HSTS_PRELOAD = True
X_FRAME_OPTIONS = "DENY"

# ── CORS ─────────────────────────────────────────────
CORS_ALLOW_ALL_ORIGINS = False
# CORS_ALLOWED_ORIGINS is set from env in base.py

# ── LOGGING ──────────────────────────────────────────
LOGGING["root"]["level"] = "WARNING"  # noqa: F405

# ── SENTRY (error tracking) ─────────────────────────
import sentry_sdk  # noqa: E402
from decouple import config as env_config  # noqa: E402

SENTRY_DSN = env_config("SENTRY_DSN", default="")
if SENTRY_DSN:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        traces_sample_rate=0.1,  # 10% of requests traced
        profiles_sample_rate=0.1,
    )

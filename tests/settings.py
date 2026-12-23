import os

os.environ.setdefault("SECRET_KEY", "a-key-that-is-only-ever-used-by-the-tests")
os.environ.setdefault("SECURE_SSL_REDIRECT", "false")
os.environ["REDIS_URL"] = ""

from config.settings import *  # noqa: F403

PASSWORD_HASHERS = ["django.contrib.auth.hashers.MD5PasswordHasher"]  # fast, for tests only
EMAIL_BACKEND = "django.core.mail.backends.locmem.EmailBackend"
CELERY_TASK_ALWAYS_EAGER = True
CELERY_TASK_EAGER_PROPAGATES = True
WHITENOISE_AUTOREFRESH = True  # serve static files without running collectstatic first

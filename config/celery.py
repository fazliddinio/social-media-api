"""
Celery application configuration.

WHY this file: Celery needs its own application instance that
discovers tasks from all Django apps. This file is imported
in config/__init__.py to ensure the app is loaded when Django starts.
"""

import os

from celery import Celery

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings.development")

app = Celery("social_media_api")

# Load task modules from all registered Django app configs.
# namespace='CELERY' means all celery-related settings must have CELERY_ prefix.
app.config_from_object("django.conf:settings", namespace="CELERY")

# Auto-discover tasks.py files in all installed apps
app.autodiscover_tasks()


@app.task(bind=True, ignore_result=True)
def debug_task(self):
    """Debug task to verify Celery is working."""
    print(f"Request: {self.request!r}")

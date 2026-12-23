from datetime import timedelta

from celery import shared_task
from django.utils import timezone

from .services import purge_deleted

KEEP_DELETED_FOR = timedelta(days=30)


@shared_task
def purge_deleted_posts():
    purge_deleted(older_than=timezone.now() - KEEP_DELETED_FOR)

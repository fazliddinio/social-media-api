import uuid

from django.db import models
from django.utils import timezone


class UUIDModel(models.Model):
    """Ids that appear in URLs are random, so nobody can walk through them one by one."""

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class CreatedAtModel(models.Model):
    created_at = models.DateTimeField(default=timezone.now, editable=False)

    class Meta:
        abstract = True


class SoftDeleteModel(models.Model):
    """Deleted rows are hidden at once and removed for good later by a scheduled task."""

    deleted_at = models.DateTimeField(null=True, blank=True, editable=False)

    class Meta:
        abstract = True

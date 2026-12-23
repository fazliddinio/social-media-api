"""
Shared model mixins for DRY model definitions.
"""

import uuid


from django.db import models


class UUIDMixin(models.Model):
    """
    Use UUID as primary key instead of auto-incrementing integers.

    WHY UUID PKs:
    - No information leaking (can't guess total count or next ID)
    - Safe for public URLs (no sequential scraping)
    - Globally unique — safe for distributed systems / merging databases
    """

    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)

    class Meta:
        abstract = True


class TimestampMixin(models.Model):
    """
    Automatically track when a record is created and last updated.
    """

    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        abstract = True
        ordering = ["-created_at"]


class SoftDeleteMixin(models.Model):
    """
    Soft delete pattern — mark records as deleted instead of removing
    from the database. This preserves referential integrity and allows
    data recovery.

    WHY soft delete: Hard deletes break foreign key references,
    lose historical data, and make debugging production issues impossible.
    """

    is_deleted = models.BooleanField(default=False, db_index=True)
    deleted_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        abstract = True

    def soft_delete(self):
        from django.utils import timezone

        self.is_deleted = True
        self.deleted_at = timezone.now()
        self.save(update_fields=["is_deleted", "deleted_at"])

    def restore(self):
        self.is_deleted = False
        self.deleted_at = None
        self.save(update_fields=["is_deleted", "deleted_at"])

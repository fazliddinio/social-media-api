"""
Follow model — self-referential M2M relationship between users.

WHY a dedicated Follow model (not ManyToManyField):
- Need extra fields (status, created_at) that M2M intermediary tables don't support.
- Need to query follow requests (pending status) separately.
- Need to enforce unique constraints and prevent self-follows.
"""

from django.conf import settings
from django.db import models

from common.mixins import TimestampMixin


class Follow(TimestampMixin, models.Model):
    """
    Represents a follow relationship between two users.

    Status can be:
    - 'accepted': Target is public, or private target approved the request.
    - 'pending': Target is private, request awaiting approval.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending"
        ACCEPTED = "accepted", "Accepted"

    follower = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="following_set",
        help_text="User who initiated the follow.",
    )
    following = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="followers_set",
        help_text="User being followed.",
    )
    status = models.CharField(
        max_length=10,
        choices=Status.choices,
        default=Status.ACCEPTED,
        db_index=True,
    )

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            # Prevent duplicate follows
            models.UniqueConstraint(
                fields=["follower", "following"],
                name="unique_follow",
            ),
            # Prevent self-follows
            models.CheckConstraint(
                check=~models.Q(follower=models.F("following")),
                name="no_self_follow",
            ),
        ]

    def __str__(self):
        return f"@{self.follower.username} → @{self.following.username} ({self.status})"

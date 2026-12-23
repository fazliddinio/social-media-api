"""
Like model using Django's ContentType framework (Generic Relations).

WHY Generic Relations: The Like model can like BOTH posts AND comments
(and potentially any future model). Instead of creating separate
PostLike and CommentLike models, we use a single Like model with
a GenericForeignKey that can point to any model.

This is implemented via Django's ContentType framework:
- content_type: identifies WHICH model (Post, Comment, etc.)
- object_id: the PK of the specific instance
- content_object: the actual related object (via GenericForeignKey)
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from common.mixins import TimestampMixin


class Like(TimestampMixin, models.Model):
    """
    Generic like model — can like any model (Post, Comment, etc.).

    Uses ContentType framework for polymorphic relations.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="likes",
    )

    # Generic Foreign Key fields — point to any model
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        help_text="Type of the liked object (Post, Comment, etc.)",
    )
    object_id = models.UUIDField(
        help_text="UUID of the liked object.",
    )
    content_object = GenericForeignKey("content_type", "object_id")

    class Meta:
        ordering = ["-created_at"]
        # Prevent duplicate likes (same user can't like the same object twice)
        constraints = [
            models.UniqueConstraint(
                fields=["user", "content_type", "object_id"],
                name="unique_like",
            )
        ]
        indexes = [
            models.Index(fields=["content_type", "object_id"]),
        ]

    def __str__(self):
        return f"{self.user.username} liked {self.content_type.model}:{self.object_id}"

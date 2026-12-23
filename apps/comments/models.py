"""
Comment model — supports threaded/nested replies with depth limiting.

WHY adjacency list (parent_comment FK to self):
- Simple to implement and query.
- Works well with limited depth (max depth=2 in our case).
- Alternative (MPTT/nested sets) is overkill for 2-level nesting.

WHY max depth=2:
- Keeps the UI clean (top-level → reply → reply-to-reply).
- Deeper nesting becomes unreadable on mobile.
- Twitter/Instagram use similar shallow nesting.
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from common.mixins import UUIDMixin, TimestampMixin, SoftDeleteMixin


class Comment(UUIDMixin, TimestampMixin, SoftDeleteMixin, models.Model):
    """
    Comment on a post, with support for nested replies (max depth=2).
    """

    MAX_DEPTH = 2

    post = models.ForeignKey(
        "posts.Post",
        on_delete=models.CASCADE,
        related_name="comments",
        help_text="The post this comment belongs to.",
    )
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="comments",
    )
    parent_comment = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
        help_text="Parent comment for nested replies. NULL for top-level comments.",
    )
    content = models.TextField(
        max_length=500,
        help_text="Comment text. Max 500 characters.",
    )
    depth = models.PositiveSmallIntegerField(
        default=0,
        help_text="Nesting depth: 0=top-level, 1=reply, 2=reply-to-reply.",
    )
    like_count = models.PositiveIntegerField(default=0)

    # Generic relation to likes
    likes = GenericRelation("likes.Like", related_query_name="comment")

    class Meta:
        ordering = ["created_at"]
        indexes = [
            models.Index(fields=["post", "created_at"]),
            models.Index(fields=["parent_comment", "created_at"]),
        ]

    def __str__(self):
        return f"Comment by @{self.author.username} on Post {self.post_id}"

"""
Post and Media models.

WHY separate Media model: Posts can have multiple media attachments.
A separate model with a ForeignKey gives us flexibility to store
metadata (dimensions, duration, alt text) per file, and supports
any number of attachments.
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericRelation
from django.db import models

from common.mixins import UUIDMixin, TimestampMixin, SoftDeleteMixin


class Post(UUIDMixin, TimestampMixin, SoftDeleteMixin, models.Model):
    """
    Core content model — the "tweet" or "post" of the platform.

    Supports four post types:
    - original: a standalone post
    - repost: sharing someone else's post (no additional content)
    - quote_repost: sharing with added commentary
    - reply: a response to another post (threaded conversation)
    """

    class PostType(models.TextChoices):
        ORIGINAL = "original", "Original"
        REPOST = "repost", "Repost"
        QUOTE_REPOST = "quote_repost", "Quote Repost"
        REPLY = "reply", "Reply"

    class Visibility(models.TextChoices):
        PUBLIC = "public", "Public"
        FOLLOWERS_ONLY = "followers_only", "Followers Only"
        PRIVATE = "private", "Private"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="posts",
        help_text="User who created this post.",
    )
    content = models.TextField(
        max_length=280,
        blank=True,
        help_text="Post text content. Max 280 characters (like Twitter).",
    )
    post_type = models.CharField(
        max_length=15,
        choices=PostType.choices,
        default=PostType.ORIGINAL,
        db_index=True,
    )
    parent_post = models.ForeignKey(
        "self",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="replies",
        help_text="Parent post for replies and quotes. NULL for original posts.",
    )
    visibility = models.CharField(
        max_length=15,
        choices=Visibility.choices,
        default=Visibility.PUBLIC,
        db_index=True,
    )

    # ── Denormalized Counters ────────────────────────
    # WHY denormalized: Counting via JOINs (COUNT(*)) on every post
    # view is expensive. These counters are updated atomically using
    # F() expressions when likes/comments/reposts change.
    like_count = models.PositiveIntegerField(default=0, db_index=True)
    comment_count = models.PositiveIntegerField(default=0)
    repost_count = models.PositiveIntegerField(default=0)

    # Generic relation to likes — allows reverse lookups: post.likes.all()
    likes = GenericRelation("likes.Like", related_query_name="post")

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["-created_at", "author"]),
            models.Index(fields=["author", "-created_at"]),
            models.Index(fields=["post_type", "-created_at"]),
            models.Index(fields=["-like_count"]),
        ]

    def __str__(self):
        return f"Post by @{self.author.username}: {self.content[:50]}"


class Media(UUIDMixin, TimestampMixin, models.Model):
    """
    Media attachments for posts (images, videos, GIFs).

    WHY a separate model: Each media file needs its own metadata
    (dimensions, thumbnails, alt text). A ManyToMany or separate
    table is cleaner than JSONField for this structured data.
    """

    class MediaType(models.TextChoices):
        IMAGE = "image", "Image"
        VIDEO = "video", "Video"
        GIF = "gif", "GIF"

    post = models.ForeignKey(
        Post,
        on_delete=models.CASCADE,
        related_name="media",
        help_text="Post this media is attached to.",
    )
    file = models.FileField(
        upload_to="posts/media/%Y/%m/",
        help_text="The media file. Uploaded to S3 in production.",
    )
    media_type = models.CharField(
        max_length=5,
        choices=MediaType.choices,
        default=MediaType.IMAGE,
    )
    width = models.PositiveIntegerField(null=True, blank=True)
    height = models.PositiveIntegerField(null=True, blank=True)
    duration = models.FloatField(
        null=True,
        blank=True,
        help_text="Duration in seconds (for video/gif).",
    )
    thumbnail_url = models.URLField(
        max_length=500,
        blank=True,
        help_text="Auto-generated thumbnail for videos.",
    )
    alt_text = models.CharField(
        max_length=300,
        blank=True,
        help_text="Accessibility description for screen readers.",
    )

    class Meta:
        ordering = ["created_at"]
        verbose_name_plural = "media"

    def __str__(self):
        return f"{self.media_type} for Post {self.post_id}"

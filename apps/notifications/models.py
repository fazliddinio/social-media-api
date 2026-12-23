"""
Notification model — polymorphic notifications for all events.

Uses ContentType framework to link to the relevant object
(post that was liked, user who followed, comment that was replied to, etc.).
"""

from django.conf import settings
from django.contrib.contenttypes.fields import GenericForeignKey
from django.contrib.contenttypes.models import ContentType
from django.db import models

from common.mixins import TimestampMixin


class Notification(TimestampMixin, models.Model):
    """
    Notification for user events (likes, follows, comments, mentions, etc.).
    """

    class NotificationType(models.TextChoices):
        LIKE_POST = "like_post", "Liked your post"
        LIKE_COMMENT = "like_comment", "Liked your comment"
        COMMENT_POST = "comment_post", "Commented on your post"
        NEW_FOLLOWER = "new_follower", "Started following you"
        FOLLOW_REQUEST = "follow_request", "Requested to follow you"
        MENTION = "mention", "Mentioned you"
        REPOST = "repost", "Reposted your post"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="notifications",
        help_text="User who receives the notification.",
    )
    sender = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="sent_notifications",
        help_text="User who triggered the notification.",
    )
    notification_type = models.CharField(
        max_length=20,
        choices=NotificationType.choices,
        db_index=True,
    )

    # Generic FK to the related object (post, comment, follow, etc.)
    content_type = models.ForeignKey(
        ContentType,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
    )
    object_id = models.CharField(max_length=255, null=True, blank=True)
    content_object = GenericForeignKey("content_type", "object_id")

    message = models.CharField(
        max_length=300,
        help_text="Auto-generated notification text.",
    )
    is_read = models.BooleanField(default=False, db_index=True)

    class Meta:
        ordering = ["-created_at"]
        indexes = [
            models.Index(fields=["recipient", "-created_at"]),
            models.Index(fields=["recipient", "is_read", "-created_at"]),
        ]

    def __str__(self):
        return f"Notification for @{self.recipient.username}: {self.message[:50]}"

    @classmethod
    def create_notification(cls, recipient, sender, notification_type, content_object=None, message=None):
        """
        Factory method to create a notification with auto-generated message.

        WHY a factory method: DRY — message generation logic in one place.
        """
        if recipient == sender:
            return None  # Don't notify yourself

        if not message:
            message = cls._generate_message(sender, notification_type)

        kwargs = {
            "recipient": recipient,
            "sender": sender,
            "notification_type": notification_type,
            "message": message,
        }

        if content_object:
            kwargs["content_type"] = ContentType.objects.get_for_model(content_object)
            kwargs["object_id"] = str(content_object.pk)

        return cls.objects.create(**kwargs)

    @staticmethod
    def _generate_message(sender, notification_type):
        """Generate human-readable notification text."""
        messages = {
            "like_post": f"@{sender.username} liked your post.",
            "like_comment": f"@{sender.username} liked your comment.",
            "comment_post": f"@{sender.username} commented on your post.",
            "new_follower": f"@{sender.username} started following you.",
            "follow_request": f"@{sender.username} requested to follow you.",
            "mention": f"@{sender.username} mentioned you in a post.",
            "repost": f"@{sender.username} reposted your post.",
        }
        return messages.get(notification_type, f"@{sender.username} interacted with your content.")

from django.conf import settings
from django.contrib.auth import get_user_model
from django.db import models
from django.db.models import Q

from common.models import CreatedAtModel


class NotificationQuerySet(models.QuerySet):
    def for_user(self, user):
        """Leaves out anything about deleted posts and comments, or from people now blocked."""
        return self.filter(
            Q(post__isnull=True) | Q(post__deleted_at__isnull=True),
            Q(comment__isnull=True) | Q(comment__deleted_at__isnull=True),
            recipient=user,
            actor__in=get_user_model().objects.visible_to(user),
        )

    def unread(self):
        return self.filter(read_at__isnull=True)


class Notification(CreatedAtModel):
    class Kind(models.TextChoices):
        LIKE = "like"
        COMMENT = "comment"
        REPLY = "reply"
        REPOST = "repost"
        QUOTE = "quote"
        MENTION = "mention"
        FOLLOW = "follow"
        FOLLOW_REQUEST = "follow_request"
        FOLLOW_ACCEPTED = "follow_accepted"

    recipient = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="notifications"
    )
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="+")
    kind = models.CharField(max_length=20, choices=Kind.choices)
    post = models.ForeignKey(
        "posts.Post", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    comment = models.ForeignKey(
        "comments.Comment", on_delete=models.CASCADE, null=True, blank=True, related_name="+"
    )
    read_at = models.DateTimeField(null=True, blank=True)

    objects = NotificationQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=["recipient", "-created_at"]),
            models.Index(
                fields=["recipient"], condition=Q(read_at__isnull=True), name="unread_notifications"
            ),
        ]

    def __str__(self):
        return f"{self.kind} for {self.recipient_id}"

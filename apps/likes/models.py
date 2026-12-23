from django.conf import settings
from django.db import models
from django.db.models import Q

from common.models import CreatedAtModel


class Like(CreatedAtModel):
    """A like on a post or on a comment. Real foreign keys let the database reject bad rows."""

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="likes"
    )
    post = models.ForeignKey(
        "posts.Post", on_delete=models.CASCADE, null=True, blank=True, related_name="likes"
    )
    comment = models.ForeignKey(
        "comments.Comment", on_delete=models.CASCADE, null=True, blank=True, related_name="likes"
    )

    class Meta:
        constraints = [
            models.CheckConstraint(
                condition=Q(post__isnull=False, comment__isnull=True)
                | Q(post__isnull=True, comment__isnull=False),
                name="like_exactly_one_thing",
            ),
            models.UniqueConstraint(fields=["user", "post"], name="like_post_once"),
            models.UniqueConstraint(fields=["user", "comment"], name="like_comment_once"),
        ]

    def __str__(self):
        return f"{self.user_id} likes {self.post_id or self.comment_id}"

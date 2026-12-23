from django.conf import settings
from django.db import models
from django.db.models import Count, Exists, OuterRef, Q, Value

from apps.posts.models import Post
from apps.relationships.models import Block
from common.models import CreatedAtModel, SoftDeleteModel, UUIDModel


class CommentQuerySet(models.QuerySet):
    def visible_to(self, viewer):
        """You see a comment if you can see its post and have no block with whoever wrote it."""
        comments = self.filter(
            deleted_at__isnull=True,
            author__is_active=True,
            post__in=Post.objects.visible_to(viewer),
        )
        if viewer.is_anonymous:
            return comments
        return comments.filter(~Exists(Block.objects.between(viewer, OuterRef("author"))))

    def for_api(self, viewer):
        if viewer.is_anonymous:
            liked = Value(False)
        else:
            liked = Exists(viewer.likes.filter(comment=OuterRef("pk")))
        return (
            self.visible_to(viewer)
            .annotate(
                liked=liked,
                reply_count=Count("replies", filter=Q(replies__deleted_at__isnull=True)),
            )
            .select_related("author")
        )


class Comment(UUIDModel, CreatedAtModel, SoftDeleteModel):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="comments")
    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="comments"
    )
    parent = models.ForeignKey(
        "self",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="replies",
        help_text="Empty for a top-level comment. Threads are one level deep.",
    )
    content = models.TextField(max_length=500)
    edited_at = models.DateTimeField(null=True, blank=True, editable=False)
    like_count = models.PositiveIntegerField(default=0, editable=False)

    objects = CommentQuerySet.as_manager()

    class Meta:
        indexes = [
            models.Index(fields=["post", "created_at"]),
            models.Index(fields=["parent", "created_at"]),
        ]

    def __str__(self):
        return f"Comment {self.pk} on post {self.post_id}"

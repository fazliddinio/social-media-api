from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone
from rest_framework.exceptions import NotFound

from apps.notifications.models import Notification
from apps.notifications.services import notify
from apps.posts.models import Post

from .models import Comment


@transaction.atomic
def add_comment(author, post, content, parent=None):
    if parent:
        # Lock the thread, so it cannot be deleted while a reply is being added to it.
        thread = parent.parent_id or parent.pk
        locked = Comment.objects.select_for_update(no_key=True)
        if not locked.filter(pk=thread, deleted_at__isnull=True).exists():
            raise NotFound
        comment = Comment.objects.create(
            author=author, post=post, content=content, parent_id=thread
        )
        notify(parent.author, author, Notification.Kind.REPLY, post=post, comment=comment)
    else:
        comment = Comment.objects.create(author=author, post=post, content=content)
        notify(post.author, author, Notification.Kind.COMMENT, post=post, comment=comment)
    Post.objects.filter(pk=post.pk).update(comment_count=F("comment_count") + 1)
    return comment


def edit_comment(comment, content):
    comment.content = content
    comment.edited_at = timezone.now()
    comment.save(update_fields=["content", "edited_at"])
    return comment


@transaction.atomic
def delete_comment(comment):
    """Deleting a comment takes its replies with it."""
    deleted = Comment.objects.filter(
        Q(pk=comment.pk) | Q(parent=comment.pk), deleted_at__isnull=True
    ).update(deleted_at=timezone.now())
    Post.objects.filter(pk=comment.post_id).update(comment_count=F("comment_count") - deleted)

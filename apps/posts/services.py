"""Every change to a post goes through here, keeping counters, hashtags and notifications right."""

import re

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F, Q
from django.utils import timezone

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Hashtag, Post, PostImage

User = get_user_model()

HASHTAG = re.compile(r"(?<![\w#])#(\w{1,50})\b")
MENTION = re.compile(r"(?<![\w@])@([A-Za-z0-9_]{3,30})\b")
MAX_MENTIONS = 10


@transaction.atomic
def create_post(author, content="", visibility=Post.Visibility.PUBLIC, repost_of=None, images=()):
    post = Post.objects.create(
        author=author, content=content, visibility=visibility, repost_of=repost_of
    )
    for image in images:
        PostImage.objects.create(post=post, file=image)
    _sync_hashtags(post)
    if repost_of:
        notify(repost_of.author, author, Notification.Kind.QUOTE, post=post)
    _notify_mentioned(post)
    return post


@transaction.atomic
def edit_post(post, **changes):
    for field, value in changes.items():
        setattr(post, field, value)
    post.edited_at = timezone.now()
    post.save(update_fields=[*changes, "edited_at"])
    _sync_hashtags(post)
    return post


@transaction.atomic
def repost(user, original):
    """Share someone's post without a comment. Repeating it returns the same repost."""
    shared, created = Post.objects.get_or_create(
        author=user, repost_of=original, content="", deleted_at=None
    )
    if created:
        Post.objects.filter(pk=original.pk).update(repost_count=F("repost_count") + 1)
        notify(original.author, user, Notification.Kind.REPOST, post=original)
    return shared


def undo_repost(user, original):
    shared = Post.objects.filter(
        author=user, repost_of=original, content="", deleted_at__isnull=True
    ).first()
    if shared:
        delete_post(shared)


@transaction.atomic
def delete_post(post):
    now = timezone.now()
    deleted = Post.objects.filter(pk=post.pk, deleted_at__isnull=True).update(deleted_at=now)
    if not deleted:
        return
    if post.kind == Post.Kind.REPOST:
        Post.objects.filter(pk=post.repost_of_id).update(repost_count=F("repost_count") - 1)
    # Reposts have nothing left to show. Quotes keep their own text.
    post.reposts.filter(content="", deleted_at__isnull=True).update(deleted_at=now)


def _sync_hashtags(post):
    # Sorted, so that two posts adding the same new tags lock them in the same order.
    names = sorted({name.lower() for name in HASHTAG.findall(post.content)})
    Hashtag.objects.bulk_create([Hashtag(name=name) for name in names], ignore_conflicts=True)
    post.hashtags.set(Hashtag.objects.filter(name__in=names))


def _notify_mentioned(post):
    names = {name.lower() for name in MENTION.findall(post.content)}
    mentioned = User.objects.visible_to(post.author).filter(username__in=names)
    for user in mentioned[:MAX_MENTIONS]:
        # Do not announce a post to someone who is not allowed to open it.
        if Post.objects.visible_to(user).filter(pk=post.pk).exists():
            notify(user, post.author, Notification.Kind.MENTION, post=post)


def purge_deleted(older_than):
    """Remove posts deleted before the given time for good, together with their image files."""
    posts = Post.objects.filter(Q(deleted_at__lt=older_than))
    images = list(PostImage.objects.filter(post__in=posts))
    with transaction.atomic():
        count = posts.count()
        posts.delete()
    for image in images:
        image.file.storage.delete(image.file.name)
    return count

"""Every change to follows and blocks goes through here, so the counters always match the rows."""

from django.contrib.auth import get_user_model
from django.db import transaction
from django.db.models import F

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Block, Follow

User = get_user_model()


def _shift_counts(follow, by):
    # Two people following each other at the same moment update the same two rows. Locking them in a
    # fixed order means one waits for the other instead of both waiting forever.
    ids = [follow.follower_id, follow.followed_id]
    list(User.objects.select_for_update(no_key=True).filter(pk__in=ids).order_by("pk"))
    User.objects.filter(pk=follow.follower_id).update(following_count=F("following_count") + by)
    User.objects.filter(pk=follow.followed_id).update(followers_count=F("followers_count") + by)


@transaction.atomic
def follow(follower, target):
    """Follow someone, or ask to if their account is private. Repeating it changes nothing."""
    status = Follow.Status.PENDING if target.is_private else Follow.Status.ACCEPTED
    follow, created = Follow.objects.get_or_create(
        follower=follower, followed=target, defaults={"status": status}
    )
    if created and status == Follow.Status.ACCEPTED:
        _shift_counts(follow, +1)
        notify(target, follower, Notification.Kind.FOLLOW)
    elif created:
        notify(target, follower, Notification.Kind.FOLLOW_REQUEST)
    return follow


@transaction.atomic
def unfollow(follower, target):
    """Also withdraws a pending request, and is how a rejected request is removed."""
    follow = Follow.objects.select_for_update().filter(follower=follower, followed=target).first()
    if follow is None:
        return
    follow.delete()
    if follow.status == Follow.Status.ACCEPTED:
        _shift_counts(follow, -1)


@transaction.atomic
def accept_request(follow):
    accepted = Follow.objects.filter(pk=follow.pk, status=Follow.Status.PENDING).update(
        status=Follow.Status.ACCEPTED
    )
    if accepted:
        _shift_counts(follow, +1)
        notify(follow.follower, follow.followed, Notification.Kind.FOLLOW_ACCEPTED)


@transaction.atomic
def block(blocker, target):
    """Blocking someone also ends any follow between the two."""
    Block.objects.get_or_create(blocker=blocker, blocked=target)
    unfollow(blocker, target)
    unfollow(target, blocker)


def unblock(blocker, username):
    Block.objects.filter(blocker=blocker, blocked__username=username).delete()

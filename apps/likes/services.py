"""Likes are safe to repeat: the counter moves only when a row was really added or removed."""

from django.db import transaction
from django.db.models import F

from apps.notifications.models import Notification
from apps.notifications.services import notify

from .models import Like


@transaction.atomic
def like(user, target):
    field = target._meta.model_name  # "post" or "comment"
    _, created = Like.objects.get_or_create(user=user, **{field: target})
    if created:
        _shift_count(target, +1)
        notify(target.author, user, Notification.Kind.LIKE, **{field: target})


@transaction.atomic
def unlike(user, target):
    deleted, _ = Like.objects.filter(user=user, **{target._meta.model_name: target}).delete()
    if deleted:
        _shift_count(target, -1)


def _shift_count(target, by):
    type(target).objects.filter(pk=target.pk).update(like_count=F("like_count") + by)

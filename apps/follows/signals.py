"""
Follow signals — update denormalized follower/following counts.
"""

import logging

from django.db.models import F
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from .models import Follow

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Follow)
def update_follow_counts_on_accept(sender, instance, created, **kwargs):
    """
    Increment follower/following counts when a follow is accepted.

    Handles two cases:
    1. Follow created with status='accepted' (public accounts) — created=True
    2. Pending follow request updated to 'accepted' — created=False

    WHY we track _original_status: Without it, every save() on an already-accepted
    Follow would increment counters again (double-counting bug).
    """
    if instance.status != "accepted":
        return

    if created:
        # New follow on a public account — always increment
        type(instance.follower).objects.filter(pk=instance.follower_id).update(
            following_count=F("following_count") + 1
        )
        type(instance.following).objects.filter(pk=instance.following_id).update(
            followers_count=F("followers_count") + 1
        )
    elif getattr(instance, "_status_changed_to_accepted", False):
        # Pending → accepted transition (set by the view before .save())
        type(instance.follower).objects.filter(pk=instance.follower_id).update(
            following_count=F("following_count") + 1
        )
        type(instance.following).objects.filter(pk=instance.following_id).update(
            followers_count=F("followers_count") + 1
        )


@receiver(post_delete, sender=Follow)
def decrement_follow_counts(sender, instance, **kwargs):
    """Decrement follower/following counts when a follow is removed."""
    if instance.status == "accepted":
        type(instance.follower).objects.filter(pk=instance.follower_id).update(
            following_count=F("following_count") - 1
        )
        type(instance.following).objects.filter(pk=instance.following_id).update(
            followers_count=F("followers_count") - 1
        )

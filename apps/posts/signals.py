"""
Post signals — update counters and trigger side effects.

WHY signals for counters: Signals ensure counters are ALWAYS updated
regardless of where the post/reply is created (view, admin, management
command, Celery task). Putting this logic only in the view would miss
other creation paths.
"""

import logging

from django.db.models import F
from django.db.models.signals import post_save, post_delete
from django.dispatch import receiver

from .models import Post

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Post)
def update_counters_on_post_create(sender, instance, created, **kwargs):
    """Update parent post's comment_count and author's posts_count when a new post is created."""
    if not created:
        return

    # Update author's post count
    if instance.author:
        type(instance.author).objects.filter(pk=instance.author_id).update(
            posts_count=F("posts_count") + 1
        )

    # If this is a reply, increment parent's comment_count
    if instance.post_type == "reply" and instance.parent_post:
        Post.objects.filter(pk=instance.parent_post_id).update(
            comment_count=F("comment_count") + 1
        )

    # If this is a repost, increment parent's repost_count
    if instance.post_type in ("repost", "quote_repost") and instance.parent_post:
        Post.objects.filter(pk=instance.parent_post_id).update(
            repost_count=F("repost_count") + 1
        )

    logger.debug("Post created: %s (type=%s)", instance.id, instance.post_type)

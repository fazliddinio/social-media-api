"""
Comment signals — update post comment_count.
"""

import logging

from django.db.models import F
from django.db.models.signals import post_save
from django.dispatch import receiver

from .models import Comment

logger = logging.getLogger(__name__)


@receiver(post_save, sender=Comment)
def update_post_comment_count(sender, instance, created, **kwargs):
    """Increment the post's comment_count when a new comment is created."""
    if created and instance.post:
        from apps.posts.models import Post
        Post.objects.filter(pk=instance.post_id).update(
            comment_count=F("comment_count") + 1
        )

"""
Celery tasks for feed operations.
"""

import logging

from celery import shared_task

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3)
def fanout_post_to_followers(self, post_id: str):
    """
    Fan-out on write: push a new post to all followers' Redis feeds.
    Triggered when a new post is created.
    """
    try:
        from apps.posts.models import Post
        from apps.feed.services import FanoutFeedService

        post = Post.objects.select_related("author").get(id=post_id)
        FanoutFeedService.push_to_followers(post)

    except Exception as exc:
        logger.error("Failed to fan out post %s: %s", post_id, exc)
        raise self.retry(exc=exc)


@shared_task
def rebuild_feed_cache(user_id: str):
    """
    Rebuild a user's feed cache — called after they follow someone new.
    This ensures the new follow's posts appear in the feed immediately.
    """
    from django.core.cache import cache
    from common.utils import cache_key_feed

    # Invalidate all cached feed pages for this user
    # In practice, you'd use cache versioning. Here we clear the first page.
    cache.delete(cache_key_feed(user_id, "0"))
    logger.info("Rebuilt feed cache for user %s", user_id)

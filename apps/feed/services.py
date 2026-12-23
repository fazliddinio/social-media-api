"""
Feed generation service — implements two feed strategies.

STRATEGY A — Pull Model (default, simpler):
  On request, fetch posts from all followed users, score them,
  and cache the result in Redis for 5 minutes.

STRATEGY B — Fan-out on Write (advanced):
  When a user posts, push post_id to each follower's Redis sorted set.
  Feed reads are just Redis ZREVRANGE — extremely fast.

WHY two strategies:
- Pull is simpler and works fine for small-to-medium platforms.
- Fan-out scales better (reads are O(1) from Redis) but writes are expensive
  for users with millions of followers (the 'celebrity problem').
- We handle the celebrity problem by using pull for users with >10k followers.
"""

import logging
import math
from datetime import timedelta

from django.conf import settings
from django.core.cache import cache
from django.db.models import Q
from django.utils import timezone

from common.utils import cache_key_feed, cache_key_explore_feed

logger = logging.getLogger(__name__)


class PullFeedService:
    """
    Strategy A: Pull model — query posts on demand.

    Score formula:
        score = like_count * 0.4 + comment_count * 0.3 + recency_score * 0.3
        recency_score = 1 / (1 + hours_since_posted)

    Results are cached in Redis per user for 3 minutes.
    """

    @staticmethod
    def get_feed(user, limit=20, offset=0):
        """Get personalized feed for an authenticated user."""
        cache_key = cache_key_feed(str(user.id), str(offset))
        cached = cache.get(cache_key)
        if cached:
            return cached

        from apps.follows.models import Follow
        from apps.posts.models import Post
        from apps.users.models import Block

        # Get IDs of users this person follows
        following_ids = list(
            Follow.objects.filter(
                follower=user, status="accepted"
            ).values_list("following_id", flat=True)
        )

        # Get blocked user IDs
        blocked_ids = set()
        blocks = Block.objects.filter(
            Q(blocker=user) | Q(blocked=user)
        ).values_list("blocker_id", "blocked_id")
        for blocker_id, blocked_id in blocks:
            blocked_ids.add(str(blocker_id))
            blocked_ids.add(str(blocked_id))
        blocked_ids.discard(str(user.id))

        # Fetch posts from followed users + own posts
        posts = (
            Post.objects.filter(
                Q(author_id__in=following_ids) | Q(author=user),
                is_deleted=False,
                created_at__gte=timezone.now() - timedelta(days=7),
            )
            .exclude(author_id__in=blocked_ids)
            .exclude(visibility="private")
            .select_related("author", "parent_post__author")
            .prefetch_related("media")
        )

        # Score and sort posts
        scored_posts = []
        now = timezone.now()
        for post in posts:
            hours_old = max((now - post.created_at).total_seconds() / 3600, 0.1)
            recency_score = 1 / (1 + hours_old)
            score = (
                post.like_count * 0.4
                + post.comment_count * 0.3
                + recency_score * 0.3
            )
            scored_posts.append((score, post))

        scored_posts.sort(key=lambda x: x[0], reverse=True)
        result_posts = [p for _, p in scored_posts[offset: offset + limit]]

        # Cache for 3 minutes
        cache.set(cache_key, result_posts, timeout=180)

        return result_posts


class FanoutFeedService:
    """
    Strategy B: Fan-out on write.

    When a user posts, their post_id is pushed to every follower's
    Redis sorted set. Feed reads are just ZREVRANGE.

    Handles the celebrity problem: users with >10,000 followers
    use pull model instead of fan-out.
    """

    CELEBRITY_THRESHOLD = 10000
    FEED_KEY_PREFIX = "fanout:feed"
    MAX_FEED_SIZE = 1000  # Keep max 1000 items per user's feed

    @classmethod
    def push_to_followers(cls, post):
        """
        Push a post to all followers' feeds in Redis.
        Called as a Celery task when a new post is created.
        """
        import redis as redis_lib

        r = redis_lib.from_url(settings.REDIS_URL)
        from apps.follows.models import Follow

        follower_count = Follow.objects.filter(
            following=post.author, status="accepted"
        ).count()

        # Celebrity problem: skip fan-out for users with too many followers
        if follower_count > cls.CELEBRITY_THRESHOLD:
            logger.info(
                "Skipping fan-out for celebrity @%s (%d followers)",
                post.author.username,
                follower_count,
            )
            return

        follower_ids = Follow.objects.filter(
            following=post.author, status="accepted"
        ).values_list("follower_id", flat=True)

        pipeline = r.pipeline()
        score = post.created_at.timestamp()

        for follower_id in follower_ids:
            key = f"{cls.FEED_KEY_PREFIX}:{follower_id}"
            pipeline.zadd(key, {str(post.id): score})
            # Trim to keep feed size bounded
            pipeline.zremrangebyrank(key, 0, -(cls.MAX_FEED_SIZE + 1))

        pipeline.execute()
        logger.info("Pushed post %s to %d followers", post.id, len(list(follower_ids)))

    @classmethod
    def get_feed(cls, user, limit=20, cursor_score=None):
        """Read feed from Redis sorted set."""
        import redis as redis_lib

        r = redis_lib.from_url(settings.REDIS_URL)
        key = f"{cls.FEED_KEY_PREFIX}:{user.id}"

        if cursor_score:
            # Paginate using score (timestamp) as cursor
            post_ids_with_scores = r.zrevrangebyscore(
                key,
                max=cursor_score,
                min="-inf",
                start=0,
                num=limit,
                withscores=True,
            )
        else:
            post_ids_with_scores = r.zrevrange(
                key, 0, limit - 1, withscores=True
            )

        if not post_ids_with_scores:
            return [], None

        post_ids = [pid.decode() if isinstance(pid, bytes) else pid for pid, _ in post_ids_with_scores]
        next_cursor = post_ids_with_scores[-1][1] if len(post_ids_with_scores) >= limit else None

        from apps.posts.models import Post

        posts = (
            Post.objects.filter(id__in=post_ids, is_deleted=False)
            .select_related("author", "parent_post__author")
            .prefetch_related("media")
        )

        # Preserve Redis ordering
        post_map = {str(p.id): p for p in posts}
        ordered_posts = [post_map[pid] for pid in post_ids if pid in post_map]

        return ordered_posts, next_cursor


class ExploreFeedService:
    """
    Explore/trending feed — same for all users.

    Shows high-engagement public posts from the last 24 hours.
    Aggressively cached (10 minutes TTL).
    """

    @staticmethod
    def get_explore_feed(limit=20, offset=0):
        cache_key = cache_key_explore_feed()
        cached = cache.get(cache_key)
        if cached:
            return cached[offset: offset + limit]

        from apps.posts.models import Post

        last_24h = timezone.now() - timedelta(hours=24)
        posts = list(
            Post.objects.filter(
                is_deleted=False,
                visibility="public",
                created_at__gte=last_24h,
            )
            .select_related("author")
            .prefetch_related("media")
            .order_by("-like_count", "-comment_count", "-created_at")[:100]
        )

        # Cache the top 100 explore posts for 10 minutes
        cache.set(cache_key, posts, timeout=600)

        return posts[offset: offset + limit]

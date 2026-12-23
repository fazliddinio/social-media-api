"""
Analytics Celery tasks.

Periodic tasks for computing trending data and caching analytics snapshots.
"""

import re
from collections import Counter
from datetime import timedelta

from celery import shared_task
from django.core.cache import cache
from django.utils import timezone


@shared_task(name="apps.analytics.tasks.compute_trending_hashtags")
def compute_trending_hashtags():
    """
    Pre-compute trending hashtags every 30 minutes and cache the result.
    Runs via Celery Beat to avoid expensive on-demand computation.
    """
    from apps.posts.models import Post

    # Look at posts from the last 24 hours for trending calculation
    since = timezone.now() - timedelta(hours=24)
    recent_posts = Post.objects.filter(
        created_at__gte=since,
        is_deleted=False,
    ).values_list("content", flat=True)

    hashtag_pattern = re.compile(r"#(\w+)")
    counter = Counter()

    for content in recent_posts.iterator(chunk_size=500):
        if content:
            tags = hashtag_pattern.findall(content.lower())
            counter.update(tags)

    trending = [
        {"hashtag": f"#{tag}", "count": count}
        for tag, count in counter.most_common(50)
    ]

    # Cache for 35 minutes (slightly longer than the 30-min beat interval)
    # so the cache never goes empty between refreshes.
    cache.set("trending_hashtags_v1", trending, 60 * 35)
    return f"Computed {len(trending)} trending hashtags"


@shared_task(name="apps.analytics.tasks.compute_daily_engagement_snapshot")
def compute_daily_engagement_snapshot():
    """
    Nightly snapshot of platform-wide engagement metrics.
    Useful for internal dashboards and growth tracking.
    """
    from django.db.models import Sum

    from apps.posts.models import Post
    from apps.users.models import CustomUser

    today = timezone.now().date()
    yesterday = today - timedelta(days=1)

    user_count = CustomUser.objects.filter(is_active=True).count()
    new_users = CustomUser.objects.filter(
        created_at__date=yesterday
    ).count()

    posts_yesterday = Post.objects.filter(
        created_at__date=yesterday, is_deleted=False
    )
    post_count = posts_yesterday.count()
    engagement = posts_yesterday.aggregate(
        total_likes=Sum("like_count"),
        total_comments=Sum("comment_count"),
        total_reposts=Sum("repost_count"),
    )

    snapshot = {
        "date": str(yesterday),
        "total_active_users": user_count,
        "new_users": new_users,
        "posts_created": post_count,
        "total_likes": engagement["total_likes"] or 0,
        "total_comments": engagement["total_comments"] or 0,
        "total_reposts": engagement["total_reposts"] or 0,
    }

    # Cache daily snapshot for 25 hours so it's always accessible
    cache.set(f"daily_snapshot_{yesterday}", snapshot, 60 * 60 * 25)
    return f"Snapshot for {yesterday}: {post_count} posts, {new_users} new users"

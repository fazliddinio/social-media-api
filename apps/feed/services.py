from datetime import timedelta

from django.core.cache import cache
from django.db.models import Count, F, Q
from django.utils import timezone

from apps.posts.models import Hashtag, Post
from apps.relationships.models import Follow

EXPLORE_WINDOW = timedelta(days=7)
TRENDING_WINDOW = timedelta(days=1)
TRENDING_CACHE_SECONDS = 5 * 60


def home_feed(user):
    """Newest posts from the user and the people they follow, built when it is read.

    Working this out on read keeps blocks, privacy changes and deletions correct straight away.
    """
    followed = Follow.objects.filter(follower=user, status=Follow.Status.ACCEPTED)
    return Post.objects.for_api(user).filter(
        Q(author=user) | Q(author__in=followed.values("followed"))
    )


def explore_feed(viewer):
    """This week's public posts, most talked about first."""
    return (
        Post.objects.for_api(viewer)
        .filter(
            visibility=Post.Visibility.PUBLIC,
            author__is_private=False,
            created_at__gte=timezone.now() - EXPLORE_WINDOW,
        )
        .exclude(content="", repost_of__isnull=False)
        .annotate(score=F("like_count") + 2 * F("comment_count") + 3 * F("repost_count"))
        .order_by("-score", "-created_at", "-id")
    )


def trending_hashtags(limit=10):
    """Counts public posts only, so private posts cannot leak through a hashtag."""

    def compute():
        recent = Post.objects.public().filter(created_at__gte=timezone.now() - TRENDING_WINDOW)
        return list(
            Hashtag.objects.filter(posts__in=recent)
            .values("name")
            .annotate(post_count=Count("posts"))
            .order_by("-post_count", "name")[:limit]
        )

    return cache.get_or_set("trending-hashtags", compute, TRENDING_CACHE_SECONDS)

"""
Analytics views — user stats, post stats, trending hashtags.

Demonstrates Django ORM aggregation, annotation, Window functions,
and TruncDay for time-series data.
"""

import re
from collections import Counter
from datetime import timedelta

from django.core.cache import cache
from django.db.models import Avg, Count, Q, Sum
from django.db.models.functions import TruncDay
from django.utils import timezone
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from common.utils import cache_key_trending_hashtags


class PersonalAnalyticsView(APIView):
    """
    Personal stats dashboard for the authenticated user.

    Demonstrates Django ORM aggregation queries — computing stats
    from related models without loading individual records into memory.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Personal analytics dashboard",
        description="Returns engagement stats for the authenticated user.",
        tags=["Analytics"],
    )
    def get(self, request, *args, **kwargs):
        user = request.user

        from apps.posts.models import Post
        from apps.likes.models import Like
        from django.contrib.contenttypes.models import ContentType

        # Aggregate stats from posts
        post_stats = Post.objects.filter(
            author=user, is_deleted=False
        ).aggregate(
            total_posts=Count("id"),
            total_likes_received=Sum("like_count"),
            total_comments_received=Sum("comment_count"),
            total_reposts_received=Sum("repost_count"),
            avg_engagement=Avg("like_count"),
        )

        # Top performing post
        top_post = (
            Post.objects.filter(author=user, is_deleted=False)
            .order_by("-like_count")
            .values("id", "content", "like_count", "comment_count")
            .first()
        )

        # Engagement rate = total interactions / total posts
        total_posts = post_stats["total_posts"] or 1
        total_interactions = (
            (post_stats["total_likes_received"] or 0)
            + (post_stats["total_comments_received"] or 0)
            + (post_stats["total_reposts_received"] or 0)
        )
        avg_engagement_rate = total_interactions / total_posts

        return Response({
            "total_posts": post_stats["total_posts"] or 0,
            "total_likes_received": post_stats["total_likes_received"] or 0,
            "total_followers": user.followers_count,
            "total_following": user.following_count,
            "top_performing_post": top_post,
            "avg_engagement_rate": round(avg_engagement_rate, 2),
        })


class PostAnalyticsView(APIView):
    """
    Detailed analytics for a specific post.

    Uses TruncDay for time-series aggregation — grouping likes
    by day over the last 7 days.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Post analytics",
        description="Engagement stats and time-series data for a specific post.",
        tags=["Analytics"],
    )
    def get(self, request, post_id, *args, **kwargs):
        from apps.posts.models import Post
        from apps.likes.models import Like
        from django.contrib.contenttypes.models import ContentType

        try:
            post = Post.objects.get(id=post_id, is_deleted=False)
        except Post.DoesNotExist:
            return Response({"detail": "Post not found."}, status=404)

        # Only post author can see analytics
        if post.author != request.user:
            return Response(
                {"detail": "You can only view analytics for your own posts."},
                status=403,
            )

        # Time-series: likes per day over the last 7 days
        ct = ContentType.objects.get_for_model(Post)
        last_7d = timezone.now() - timedelta(days=7)

        likes_over_time = (
            Like.objects.filter(
                content_type=ct,
                object_id=str(post.id),
                created_at__gte=last_7d,
            )
            .annotate(day=TruncDay("created_at"))
            .values("day")
            .annotate(count=Count("id"))
            .order_by("day")
        )

        return Response({
            "post_id": str(post.id),
            "like_count": post.like_count,
            "comment_count": post.comment_count,
            "repost_count": post.repost_count,
            "likes_over_time": [
                {"date": entry["day"].isoformat(), "count": entry["count"]}
                for entry in likes_over_time
            ],
            "created_at": post.created_at.isoformat(),
        })


class TrendingHashtagsView(APIView):
    """
    Top 20 hashtags by post count in the last 24 hours.

    WHY regex extraction: We extract hashtags from post content
    using regex rather than a Hashtag model. This is simpler for
    read-heavy analytics. For write-heavy tag systems, a separate
    model would be better.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Trending hashtags",
        description="Top 20 hashtags by usage in the last 24 hours.",
        tags=["Analytics"],
    )
    def get(self, request, *args, **kwargs):
        cache_key = cache_key_trending_hashtags()
        cached = cache.get(cache_key)
        if cached:
            return Response({"trending_hashtags": cached})

        from apps.posts.models import Post

        last_24h = timezone.now() - timedelta(hours=24)
        recent_posts = Post.objects.filter(
            created_at__gte=last_24h,
            is_deleted=False,
            visibility="public",
        ).values_list("content", flat=True)

        # Extract hashtags from post content using regex
        hashtag_counter = Counter()
        hashtag_pattern = re.compile(r"#(\w+)")

        for content in recent_posts:
            hashtags = hashtag_pattern.findall(content)
            for tag in hashtags:
                hashtag_counter[tag.lower()] += 1

        # Top 20 hashtags
        top_hashtags = [
            {"hashtag": tag, "count": count}
            for tag, count in hashtag_counter.most_common(20)
        ]

        # Cache for 10 minutes (same for all users)
        cache.set(cache_key, top_hashtags, timeout=600)

        return Response({"trending_hashtags": top_hashtags})

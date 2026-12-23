"""
Feed views — personalized feed, explore feed, hashtag feed.
"""

from rest_framework import status
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from apps.posts.serializers import PostListSerializer
from common.pagination import FeedCursorPagination, LimitOffsetSearchPagination

from .services import ExploreFeedService, PullFeedService


class PersonalizedFeedView(APIView):
    """
    Personalized feed for authenticated users.

    Uses the Pull Feed strategy by default:
    - Fetches posts from followed users.
    - Scores by engagement + recency.
    - Cached per user in Redis for 3 minutes.

    Supports cursor-based pagination for infinite scroll.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(
        summary="Get personalized feed",
        description="Returns posts from followed users, scored by engagement and recency.",
        tags=["Feed"],
    )
    def get(self, request, *args, **kwargs):
        # Simple offset-based pagination for the pull model
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = min(int(request.query_params.get("limit", 20)), 50)
        except (ValueError, TypeError):
            offset = 0
            limit = 20

        posts = PullFeedService.get_feed(request.user, limit=limit + 1, offset=offset)

        # Determine if there are more results
        has_more = len(posts) > limit
        posts = posts[:limit]

        serializer = PostListSerializer(posts, many=True, context={"request": request})

        return Response({
            "results": serializer.data,
            "next_cursor": str(offset + limit) if has_more else None,
            "has_more": has_more,
        })


class ExploreFeedView(APIView):
    """
    Explore/trending feed — public content, same for all users.

    Shows high-engagement posts from the last 24 hours.
    Aggressively cached (10 minutes TTL) since it's the same for everyone.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Explore trending posts",
        description="Public trending posts from the last 24h, cached for all users.",
        tags=["Feed"],
    )
    def get(self, request, *args, **kwargs):
        try:
            offset = int(request.query_params.get("offset", 0))
            limit = min(int(request.query_params.get("limit", 20)), 50)
        except (ValueError, TypeError):
            offset = 0
            limit = 20

        posts = ExploreFeedService.get_explore_feed(limit=limit, offset=offset)
        serializer = PostListSerializer(posts, many=True, context={"request": request})

        return Response({
            "results": serializer.data,
            "has_more": len(posts) == limit,
        })


class HashtagFeedView(APIView):
    """
    Posts containing a specific hashtag.

    WHY not a separate Hashtag model: For now, we search post content
    using a simple LIKE query. For production scale, you'd extract
    hashtags into a separate model with full-text indexing.
    """

    permission_classes = [AllowAny]

    @extend_schema(
        summary="Posts by hashtag",
        description="Retrieve posts containing a specific #hashtag.",
        tags=["Feed"],
    )
    def get(self, request, hashtag, *args, **kwargs):
        from apps.posts.models import Post

        try:
            offset = int(request.query_params.get("offset", 0))
            limit = min(int(request.query_params.get("limit", 20)), 50)
        except (ValueError, TypeError):
            offset = 0
            limit = 20

        posts = (
            Post.objects.filter(
                content__icontains=f"#{hashtag}",
                is_deleted=False,
                visibility="public",
            )
            .select_related("author")
            .prefetch_related("media")
            .order_by("-created_at")[offset: offset + limit]
        )

        serializer = PostListSerializer(posts, many=True, context={"request": request})

        return Response({
            "results": serializer.data,
            "hashtag": hashtag,
            "has_more": len(posts) == limit,
        })

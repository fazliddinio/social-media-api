"""
Post views — CRUD operations, reposts, and user timelines.
"""

from django.contrib.auth import get_user_model
from django.db.models import Exists, OuterRef, Q
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from common.exceptions import ResourceNotFound
from common.pagination import StandardPagination
from common.permissions import IsOwnerOrReadOnly, IsNotBlocked
from common.throttling import PostCreateThrottle

from .filters import PostFilter
from .models import Post
from .serializers import (
    PostCreateSerializer,
    PostDetailSerializer,
    PostListSerializer,
)

User = get_user_model()


class PostViewSet(viewsets.ModelViewSet):
    """
    Post CRUD operations.

    Uses select_related and prefetch_related to prevent N+1 queries.
    Different serializers for create, list, and detail views.
    """

    pagination_class = StandardPagination
    lookup_field = "id"

    # ── Filtering & Search ───────────────────────────
    search_fields = ["content", "author__username", "author__display_name"]
    filterset_class = PostFilter
    ordering_fields = ["created_at", "like_count", "comment_count"]
    ordering = ["-created_at"]

    def get_queryset(self):
        """
        Build an optimized queryset with eager loading.

        WHY select_related/prefetch_related: Without these, accessing
        post.author and post.media for 20 posts in a list would trigger
        20+20 = 40 extra queries. With eager loading, it's just 3 queries total.
        """
        qs = (
            Post.objects.filter(is_deleted=False)
            .select_related("author", "parent_post", "parent_post__author")
            .prefetch_related("media")
        )

        # Filter out blocked users' content
        if self.request.user.is_authenticated:
            from apps.users.models import Block

            blocked_users = Block.objects.filter(
                Q(blocker=self.request.user) | Q(blocked=self.request.user)
            ).values_list("blocker_id", "blocked_id")

            blocked_ids = set()
            for blocker_id, blocked_id in blocked_users:
                blocked_ids.add(blocker_id)
                blocked_ids.add(blocked_id)
            blocked_ids.discard(self.request.user.id)

            if blocked_ids:
                qs = qs.exclude(author_id__in=blocked_ids)

        # For list view, only show public posts (or own posts + followed users)
        if self.action == "list":
            if self.request.user.is_authenticated:
                from apps.follows.models import Follow

                following_ids = Follow.objects.filter(
                    follower=self.request.user,
                    status="accepted",
                ).values_list("following_id", flat=True)

                qs = qs.filter(
                    Q(visibility="public")
                    | Q(author=self.request.user)
                    | Q(author_id__in=following_ids, visibility="followers_only")
                )
            else:
                qs = qs.filter(visibility="public")

        return qs

    def get_serializer_class(self):
        if self.action == "create":
            return PostCreateSerializer
        if self.action in ("retrieve",):
            return PostDetailSerializer
        return PostListSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve", "replies"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy"):
            return [IsAuthenticated(), IsOwnerOrReadOnly()]
        return [IsAuthenticated()]

    def get_throttles(self):
        if self.action == "create":
            return [PostCreateThrottle()]
        return super().get_throttles()

    @extend_schema(summary="List public posts", tags=["Posts"])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(summary="Create a new post", tags=["Posts"])
    def create(self, request, *args, **kwargs):
        return super().create(request, *args, **kwargs)

    @extend_schema(summary="Get post details", tags=["Posts"])
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary="Update post", tags=["Posts"])
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @extend_schema(summary="Partial update post", tags=["Posts"])
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary="Soft delete post", tags=["Posts"])
    def destroy(self, request, *args, **kwargs):
        """Soft delete — mark as deleted instead of removing from DB."""
        post = self.get_object()
        post.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(summary="Get post replies (threaded)", tags=["Posts"])
    @action(detail=True, methods=["get"], url_path="replies")
    def replies(self, request, id=None):
        """Get threaded replies for a post."""
        post = self.get_object()
        replies = (
            Post.objects.filter(
                parent_post=post,
                post_type="reply",
                is_deleted=False,
            )
            .select_related("author")
            .prefetch_related("media")
        )
        page = self.paginate_queryset(replies)
        serializer = PostListSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    @extend_schema(summary="Repost (retweet)", tags=["Posts"])
    @action(detail=True, methods=["post"], url_path="repost")
    def repost(self, request, id=None):
        """
        Create a repost (like a retweet — no additional content).

        WHY separate endpoint: Reposts have specific business logic
        (can't repost your own post, can't repost twice).
        """
        original = self.get_object()

        # Prevent self-repost
        if original.author == request.user:
            return Response(
                {"detail": "You cannot repost your own post."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Prevent duplicate reposts
        existing = Post.objects.filter(
            author=request.user,
            parent_post=original,
            post_type="repost",
            is_deleted=False,
        ).exists()
        if existing:
            return Response(
                {"detail": "You have already reposted this."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        repost = Post.objects.create(
            author=request.user,
            parent_post=original,
            post_type="repost",
            visibility=original.visibility,
        )

        return Response(
            PostDetailSerializer(repost, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(summary="Quote repost with comment", tags=["Posts"])
    @action(detail=True, methods=["post"], url_path="quote")
    def quote(self, request, id=None):
        """Quote repost — share with added commentary."""
        original = self.get_object()
        content = request.data.get("content", "")

        if not content:
            return Response(
                {"detail": "Quote reposts must include a comment."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        from common.utils import sanitize_content
        content = sanitize_content(content)

        quote = Post.objects.create(
            author=request.user,
            content=content,
            parent_post=original,
            post_type="quote_repost",
        )

        return Response(
            PostDetailSerializer(quote, context={"request": request}).data,
            status=status.HTTP_201_CREATED,
        )


class UserPostsViewSet(viewsets.ReadOnlyModelViewSet):
    """
    User-specific post views — a user's timeline, liked posts, and media posts.
    """

    serializer_class = PostListSerializer
    pagination_class = StandardPagination
    permission_classes = [AllowAny]

    def get_queryset(self):
        username = self.kwargs.get("username")
        try:
            user = User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

        base_qs = (
            Post.objects.filter(author=user, is_deleted=False)
            .select_related("author", "parent_post__author")
            .prefetch_related("media")
        )

        # Private account check
        if user.is_private and (
            not self.request.user.is_authenticated
            or self.request.user != user
        ):
            from apps.follows.models import Follow
            is_follower = Follow.objects.filter(
                follower=self.request.user,
                following=user,
                status="accepted",
            ).exists() if self.request.user.is_authenticated else False

            if not is_follower:
                return Post.objects.none()

        return base_qs

    @extend_schema(summary="Get user's posts", tags=["Posts"])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)


class UserLikedPostsView(generics.ListAPIView):
    """Posts liked by a specific user."""

    serializer_class = PostListSerializer
    pagination_class = StandardPagination
    permission_classes = [AllowAny]

    def get_queryset(self):
        username = self.kwargs.get("username")
        try:
            user = User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

        from apps.likes.models import Like
        from django.contrib.contenttypes.models import ContentType

        ct = ContentType.objects.get_for_model(Post)
        liked_post_ids = Like.objects.filter(
            user=user, content_type=ct
        ).values_list("object_id", flat=True)

        return (
            Post.objects.filter(id__in=liked_post_ids, is_deleted=False)
            .select_related("author")
            .prefetch_related("media")
        )


class UserMediaPostsView(generics.ListAPIView):
    """Posts with media by a specific user."""

    serializer_class = PostListSerializer
    pagination_class = StandardPagination
    permission_classes = [AllowAny]

    def get_queryset(self):
        username = self.kwargs.get("username")
        try:
            user = User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

        return (
            Post.objects.filter(
                author=user,
                is_deleted=False,
                media__isnull=False,
            )
            .distinct()
            .select_related("author")
            .prefetch_related("media")
        )

"""
Like views — idempotent toggle endpoint using atomic transactions.

WHY toggle (not separate like/unlike):
- Simpler client logic: one button, one endpoint.
- Idempotent: calling it multiple times doesn't create duplicates.
- Returns the new state so the client updates immediately.
"""

from django.contrib.contenttypes.models import ContentType
from django.db import transaction
from django.db.models import F
from rest_framework import status
from rest_framework.generics import ListAPIView
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from drf_spectacular.utils import extend_schema

from common.pagination import StandardPagination
from common.throttling import LikeThrottle
from common.exceptions import ResourceNotFound

from .models import Like
from .serializers import LikeSerializer, LikeToggleResponseSerializer


class PostLikeToggleView(APIView):
    """
    Toggle like on a post — like if not liked, unlike if already liked.

    Uses select_for_update() + atomic transaction to prevent race conditions
    when multiple users like the same post simultaneously.
    """

    permission_classes = [IsAuthenticated]
    throttle_classes = [LikeThrottle]

    @extend_schema(
        summary="Toggle like on a post",
        description="Like if not liked, unlike if already liked. Returns new state.",
        responses={200: LikeToggleResponseSerializer},
        tags=["Likes"],
    )
    def post(self, request, post_id):
        from apps.posts.models import Post

        ct = ContentType.objects.get_for_model(Post)

        # Use atomic transaction + select_for_update to prevent race conditions
        # WHY: Without this, two concurrent like requests could both create a like
        # or both try to update the counter, resulting in incorrect counts.
        with transaction.atomic():
            try:
                post = Post.objects.select_for_update().get(id=post_id, is_deleted=False)
            except Post.DoesNotExist:
                raise ResourceNotFound("Post not found.")

            existing_like = Like.objects.filter(
                user=request.user,
                content_type=ct,
                object_id=post.id,
            ).first()

            if existing_like:
                # Unlike — delete the like and decrement counter
                existing_like.delete()
                # Use F() for atomic counter update
                Post.objects.filter(pk=post.pk).update(like_count=F("like_count") - 1)
                post.refresh_from_db()
                liked = False
            else:
                # Like — create like and increment counter
                Like.objects.create(
                    user=request.user,
                    content_type=ct,
                    object_id=post.id,
                )
                Post.objects.filter(pk=post.pk).update(like_count=F("like_count") + 1)
                post.refresh_from_db()
                liked = True

        return Response(
            {"liked": liked, "like_count": post.like_count},
            status=status.HTTP_200_OK,
        )


class PostLikeListView(ListAPIView):
    """List users who liked a post."""

    serializer_class = LikeSerializer
    permission_classes = [AllowAny]
    pagination_class = StandardPagination

    def get_queryset(self):
        from apps.posts.models import Post

        post_id = self.kwargs.get("post_id")
        ct = ContentType.objects.get_for_model(Post)

        # Verify post exists
        if not Post.objects.filter(id=post_id, is_deleted=False).exists():
            raise ResourceNotFound("Post not found.")

        return (
            Like.objects.filter(content_type=ct, object_id=post_id)
            .select_related("user")
        )

    @extend_schema(summary="List users who liked a post", tags=["Likes"])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)


class CommentLikeToggleView(APIView):
    """Toggle like on a comment — same pattern as post likes."""

    permission_classes = [IsAuthenticated]
    throttle_classes = [LikeThrottle]

    @extend_schema(
        summary="Toggle like on a comment",
        responses={200: LikeToggleResponseSerializer},
        tags=["Likes"],
    )
    def post(self, request, comment_id):
        from apps.comments.models import Comment

        ct = ContentType.objects.get_for_model(Comment)

        with transaction.atomic():
            try:
                comment = Comment.objects.select_for_update().get(
                    id=comment_id, is_deleted=False
                )
            except Comment.DoesNotExist:
                raise ResourceNotFound("Comment not found.")

            existing_like = Like.objects.filter(
                user=request.user,
                content_type=ct,
                object_id=comment.id,
            ).first()

            if existing_like:
                existing_like.delete()
                Comment.objects.filter(pk=comment.pk).update(
                    like_count=F("like_count") - 1
                )
                comment.refresh_from_db()
                liked = False
            else:
                Like.objects.create(
                    user=request.user,
                    content_type=ct,
                    object_id=comment.id,
                )
                Comment.objects.filter(pk=comment.pk).update(
                    like_count=F("like_count") + 1
                )
                comment.refresh_from_db()
                liked = True

        return Response(
            {"liked": liked, "like_count": comment.like_count},
            status=status.HTTP_200_OK,
        )

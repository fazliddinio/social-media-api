"""
Comment views — CRUD for comments and nested replies.
"""

from rest_framework import generics, status, viewsets
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from common.exceptions import ResourceNotFound
from common.pagination import StandardPagination
from common.permissions import IsOwnerOrReadOnly

from .models import Comment
from .serializers import (
    CommentCreateSerializer,
    CommentReplySerializer,
    CommentSerializer,
)


class PostCommentListCreateView(generics.ListCreateAPIView):
    """
    List top-level comments on a post and create new ones.
    """

    pagination_class = StandardPagination

    def get_serializer_class(self):
        if self.request.method == "POST":
            return CommentCreateSerializer
        return CommentSerializer

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated()]

    def get_queryset(self):
        from apps.posts.models import Post

        post_id = self.kwargs.get("post_id")
        if not Post.objects.filter(id=post_id, is_deleted=False).exists():
            raise ResourceNotFound("Post not found.")

        return (
            Comment.objects.filter(
                post_id=post_id,
                parent_comment__isnull=True,  # Top-level comments only
            )
            .select_related("author")
            .prefetch_related("replies__author")
        )

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        ctx["post_id"] = self.kwargs.get("post_id")
        return ctx

    @extend_schema(summary="List top-level comments on a post", tags=["Comments"])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Create a comment on a post", tags=["Comments"])
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class CommentDetailView(generics.RetrieveUpdateDestroyAPIView):
    """
    Retrieve, update, or delete a single comment.
    """

    serializer_class = CommentSerializer
    lookup_field = "id"
    lookup_url_kwarg = "comment_id"

    def get_permissions(self):
        if self.request.method == "GET":
            return [AllowAny()]
        return [IsAuthenticated(), IsOwnerOrReadOnly()]

    def get_queryset(self):
        return (
            Comment.objects.filter(is_deleted=False)
            .select_related("author")
            .prefetch_related("replies__author")
        )

    @extend_schema(summary="Get a single comment with replies", tags=["Comments"])
    def get(self, request, *args, **kwargs):
        return super().get(request, *args, **kwargs)

    @extend_schema(summary="Edit own comment", tags=["Comments"])
    def patch(self, request, *args, **kwargs):
        return super().patch(request, *args, **kwargs)

    @extend_schema(summary="Soft delete a comment", tags=["Comments"])
    def delete(self, request, *args, **kwargs):
        """Soft delete — preserves thread structure."""
        comment = self.get_object()
        comment.soft_delete()
        return Response(status=status.HTTP_204_NO_CONTENT)

    # Disable full PUT updates for comments
    def put(self, request, *args, **kwargs):
        return Response(
            {"detail": "Use PATCH for comment updates."},
            status=status.HTTP_405_METHOD_NOT_ALLOWED,
        )


class CommentReplyView(generics.CreateAPIView):
    """
    Create a reply to an existing comment.
    Enforces max depth of 2.
    """

    serializer_class = CommentReplySerializer
    permission_classes = [IsAuthenticated]

    def get_serializer_context(self):
        ctx = super().get_serializer_context()
        try:
            parent = Comment.objects.get(
                id=self.kwargs["comment_id"],
                is_deleted=False,
            )
        except Comment.DoesNotExist:
            raise ResourceNotFound("Comment not found.")
        ctx["parent_comment"] = parent
        return ctx

    @extend_schema(summary="Reply to a comment (max depth=2)", tags=["Comments"])
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)

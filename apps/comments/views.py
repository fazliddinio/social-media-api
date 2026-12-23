from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import status
from rest_framework.generics import (
    ListAPIView,
    RetrieveUpdateDestroyAPIView,
    get_object_or_404,
)
from rest_framework.permissions import IsAuthenticatedOrReadOnly
from rest_framework.response import Response

from apps.posts.models import Post
from common.pagination import OldestFirstPagination
from common.permissions import CanModerateComment
from common.views import ChildListMixin

from . import services
from .models import Comment
from .serializers import CommentSerializer


class CommentListView(ChildListMixin, ListAPIView):
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly]
    pagination_class = OldestFirstPagination
    throttle_scope = None
    queryset = Comment.objects.all()

    def post(self, request, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        comment = self.add(serializer.validated_data["content"])
        saved = Comment.objects.for_api(request.user).get(pk=comment.pk)
        return Response(self.get_serializer(saved).data, status=status.HTTP_201_CREATED)


@extend_schema(tags=["Comments"])
@extend_schema_view(
    get=extend_schema(summary="List comments on a post"),
    post=extend_schema(summary="Comment on a post", responses={201: CommentSerializer}),
)
class PostCommentsView(CommentListView):
    def get_post(self):
        posts = Post.objects.visible_to(self.request.user).select_related("author")
        return get_object_or_404(posts, pk=self.kwargs["post_id"])

    def get_children(self):
        return Comment.objects.for_api(self.request.user).filter(post=self.get_post(), parent=None)

    def add(self, content):
        return services.add_comment(self.request.user, self.get_post(), content)


@extend_schema(tags=["Comments"])
@extend_schema_view(
    get=extend_schema(summary="List replies to a comment"),
    post=extend_schema(
        summary="Reply to a comment",
        description="Replying to a reply adds to the same thread.",
        responses={201: CommentSerializer},
    ),
)
class CommentRepliesView(CommentListView):
    def get_parent(self):
        comments = Comment.objects.visible_to(self.request.user).select_related("author", "post")
        return get_object_or_404(comments, pk=self.kwargs["pk"])

    def get_children(self):
        return Comment.objects.for_api(self.request.user).filter(parent=self.get_parent())

    def add(self, content):
        parent = self.get_parent()
        return services.add_comment(self.request.user, parent.post, content, parent=parent)


@extend_schema(tags=["Comments"])
@extend_schema_view(
    get=extend_schema(summary="Get a comment"),
    patch=extend_schema(summary="Edit your comment"),
    delete=extend_schema(
        summary="Delete a comment",
        description="You can delete your own comments, and any comment on your own post.",
    ),
)
class CommentView(RetrieveUpdateDestroyAPIView):
    http_method_names = ["get", "patch", "delete", "head", "options"]
    serializer_class = CommentSerializer
    permission_classes = [IsAuthenticatedOrReadOnly, CanModerateComment]
    queryset = Comment.objects.all()

    def get_queryset(self):
        return Comment.objects.for_api(self.request.user).select_related("post")

    def perform_update(self, serializer):
        content = serializer.validated_data.get("content")
        if content is not None:
            services.edit_comment(serializer.instance, content)

    def perform_destroy(self, comment):
        services.delete_comment(comment)

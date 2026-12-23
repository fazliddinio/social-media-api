from django.contrib.auth import get_user_model
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView, get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.comments.models import Comment
from apps.posts.models import Post
from common.views import ChildListMixin

from . import services
from .models import Like
from .serializers import LikerSerializer

User = get_user_model()


class LikeView(GenericAPIView):
    def get_queryset(self):
        return self.queryset.visible_to(self.request.user).select_related("author")

    @extend_schema(tags=["Likes"], summary="Like", request=None, responses={204: None})
    def put(self, request, pk):
        services.like(request.user, self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(tags=["Likes"], summary="Remove your like", responses={204: None})
    def delete(self, request, pk):
        services.unlike(request.user, self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)


class PostLikeView(LikeView):
    queryset = Post.objects.all()


class CommentLikeView(LikeView):
    queryset = Comment.objects.all()


@extend_schema(tags=["Likes"], summary="List who liked a post")
class PostLikersView(ChildListMixin, ListAPIView):
    serializer_class = LikerSerializer
    permission_classes = [AllowAny]
    queryset = Like.objects.all()

    def get_children(self):
        viewer = self.request.user
        post = get_object_or_404(Post.objects.visible_to(viewer), pk=self.kwargs["post_id"])
        return post.likes.filter(user__in=User.objects.visible_to(viewer)).select_related("user")

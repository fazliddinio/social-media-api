from drf_spectacular.utils import extend_schema
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.posts.models import Post
from apps.posts.serializers import PostSerializer
from common.pagination import RankedPagination
from common.views import ChildListMixin

from . import services
from .serializers import TrendingHashtagSerializer


@extend_schema(tags=["Feed"], summary="Posts from people you follow, newest first")
class HomeFeedView(ChildListMixin, ListAPIView):
    serializer_class = PostSerializer
    queryset = Post.objects.all()

    def get_children(self):
        return services.home_feed(self.request.user)


@extend_schema(tags=["Feed"], summary="This week's most talked about public posts")
class ExploreFeedView(ListAPIView):
    serializer_class = PostSerializer
    permission_classes = [AllowAny]
    pagination_class = RankedPagination
    queryset = Post.objects.all()

    def get_queryset(self):
        return services.explore_feed(self.request.user)


@extend_schema(tags=["Feed"], summary="Posts with a hashtag, newest first")
class HashtagFeedView(ChildListMixin, ListAPIView):
    serializer_class = PostSerializer
    permission_classes = [AllowAny]
    queryset = Post.objects.all()

    def get_children(self):
        name = self.kwargs["name"].lower()
        return Post.objects.for_api(self.request.user).filter(hashtags__name=name)


class TrendingHashtagsView(GenericAPIView):
    serializer_class = TrendingHashtagSerializer
    permission_classes = [AllowAny]
    pagination_class = None

    @extend_schema(
        tags=["Feed"],
        summary="Hashtags used most in the last 24 hours",
        responses=TrendingHashtagSerializer(many=True),
    )
    def get(self, request):
        return Response(self.get_serializer(services.trending_hashtags(), many=True).data)

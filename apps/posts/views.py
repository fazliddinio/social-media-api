from datetime import timedelta

from django.contrib.auth import get_user_model
from django.db.models import Count, Sum
from django.db.models.functions import Coalesce, TruncDate
from django.utils import timezone
from drf_spectacular.utils import extend_schema, extend_schema_view
from rest_framework import mixins, status, viewsets
from rest_framework.decorators import action
from rest_framework.filters import SearchFilter
from rest_framework.generics import GenericAPIView, ListAPIView, get_object_or_404
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response

from common.permissions import IsAuthor
from common.views import ChildListMixin

from . import services
from .models import Post
from .serializers import (
    MyStatsSerializer,
    PostCreateSerializer,
    PostSerializer,
    PostStatsSerializer,
    PostUpdateSerializer,
    shareable,
)

User = get_user_model()


@extend_schema(tags=["Posts"])
@extend_schema_view(
    list=extend_schema(summary="List the newest posts you can see"),
    retrieve=extend_schema(summary="Get a post"),
    create=extend_schema(summary="Write a post, or quote one", responses={201: PostSerializer}),
    partial_update=extend_schema(
        summary="Edit your post", request=PostUpdateSerializer, responses=PostSerializer
    ),
    destroy=extend_schema(summary="Delete your post"),
)
class PostViewSet(
    mixins.ListModelMixin,
    mixins.RetrieveModelMixin,
    mixins.DestroyModelMixin,
    viewsets.GenericViewSet,
):
    serializer_class = PostSerializer
    queryset = Post.objects.all()
    filter_backends = [SearchFilter]
    search_fields = ["content"]
    lookup_value_converter = "uuid"

    def get_queryset(self):
        return Post.objects.for_api(self.request.user)

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("partial_update", "destroy", "stats"):
            return [IsAuthenticated(), IsAuthor()]
        return [IsAuthenticated()]

    def get_throttles(self):
        self.throttle_scope = "posting" if self.action == "create" else None
        return super().get_throttles()

    def respond_with(self, post, code=status.HTTP_200_OK):
        """Read the post back the way every other endpoint shows it."""
        return Response(self.get_serializer(self.get_queryset().get(pk=post.pk)).data, status=code)

    @extend_schema(request=PostCreateSerializer)
    def create(self, request):
        serializer = PostCreateSerializer(data=request.data, context=self.get_serializer_context())
        serializer.is_valid(raise_exception=True)
        return self.respond_with(serializer.save(), status.HTTP_201_CREATED)

    def partial_update(self, request, pk):
        serializer = PostUpdateSerializer(self.get_object(), data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        return self.respond_with(serializer.save())

    def perform_destroy(self, post):
        services.delete_post(post)

    @extend_schema(summary="Repost", request=None, responses=PostSerializer)
    @action(detail=True, methods=["put"], filter_backends=[])
    def repost(self, request, pk):
        return self.respond_with(services.repost(request.user, shareable(self.get_object())))

    @extend_schema(summary="Undo a repost", responses={204: None})
    @repost.mapping.delete
    def undo_repost(self, request, pk):
        post = self.get_object()
        services.undo_repost(
            request.user, post.repost_of if post.kind == Post.Kind.REPOST else post
        )
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(summary="See how your post is doing", responses=PostStatsSerializer)
    @action(detail=True, filter_backends=[], serializer_class=PostStatsSerializer)
    def stats(self, request, pk):
        post = self.get_object()
        week_ago = timezone.now() - timedelta(days=7)
        post.likes_by_day = (
            post.likes.filter(created_at__gte=week_ago)
            .values(date=TruncDate("created_at"))
            .annotate(likes=Count("id"))
            .order_by("date")
        )
        return Response(self.get_serializer(post).data)


@extend_schema(tags=["Posts"], summary="List a user's posts")
class UserPostsView(ChildListMixin, ListAPIView):
    serializer_class = PostSerializer
    permission_classes = [AllowAny]
    queryset = Post.objects.all()

    def get_children(self):
        viewer = self.request.user
        author = get_object_or_404(
            User.objects.visible_to(viewer), username=self.kwargs["username"]
        )
        return Post.objects.for_api(viewer).filter(author=author)


@extend_schema(tags=["Posts"], summary="List posts you liked")
class LikedPostsView(ChildListMixin, ListAPIView):
    serializer_class = PostSerializer
    queryset = Post.objects.all()

    def get_children(self):
        viewer = self.request.user
        return Post.objects.for_api(viewer).filter(pk__in=viewer.likes.values("post"))


@extend_schema(tags=["Users"], summary="Totals across your posts")
class MyStatsView(GenericAPIView):
    serializer_class = MyStatsSerializer

    def get(self, request):
        posts = Post.objects.filter(author=request.user, deleted_at__isnull=True)
        totals = posts.aggregate(
            posts=Count("pk"),
            likes_received=Coalesce(Sum("like_count"), 0),
            comments_received=Coalesce(Sum("comment_count"), 0),
            reposts_received=Coalesce(Sum("repost_count"), 0),
        )
        top = posts.filter(like_count__gt=0).order_by("-like_count", "-created_at").first()
        return Response(self.get_serializer({**totals, "top_post": top and top.pk}).data)

from django.contrib.auth import get_user_model
from django.db.models import Count
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.generics import GenericAPIView, ListAPIView, get_object_or_404
from rest_framework.permissions import AllowAny
from rest_framework.response import Response

from apps.users.serializers import SuggestionSerializer
from common.views import ChildListMixin

from . import services
from .models import Block, Follow
from .serializers import (
    BlockSerializer,
    FollowerSerializer,
    FollowingSerializer,
    FollowStatusSerializer,
)

User = get_user_model()


class FollowView(GenericAPIView):
    serializer_class = FollowStatusSerializer

    def get_target(self):
        users = User.objects.visible_to(self.request.user)
        target = get_object_or_404(users, username=self.kwargs["username"])
        if target == self.request.user:
            raise ValidationError({"detail": "You cannot follow yourself."})
        return target

    @extend_schema(
        tags=["Relationships"],
        summary="Follow a user",
        description="Private accounts receive a request, and the status stays pending until then.",
        request=None,
    )
    def put(self, request, username):
        follow = services.follow(request.user, self.get_target())
        return Response(self.get_serializer(follow).data)

    @extend_schema(
        tags=["Relationships"], summary="Unfollow, or withdraw a request", responses={204: None}
    )
    def delete(self, request, username):
        services.unfollow(request.user, self.get_target())
        return Response(status=status.HTTP_204_NO_CONTENT)


class BlockView(GenericAPIView):
    @extend_schema(
        tags=["Relationships"], summary="Block a user", request=None, responses={204: None}
    )
    def put(self, request, username):
        target = get_object_or_404(User, username=username, is_active=True)
        if target == request.user:
            raise ValidationError({"detail": "You cannot block yourself."})
        services.block(request.user, target)
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(tags=["Relationships"], summary="Unblock a user", responses={204: None})
    def delete(self, request, username):
        services.unblock(request.user, username)
        return Response(status=status.HTTP_204_NO_CONTENT)


class ConnectionListView(ChildListMixin, ListAPIView):
    """Shared by followers and following: a private account shows them to its followers only."""

    permission_classes = [AllowAny]
    queryset = Follow.objects.all()

    def get_owner(self):
        viewer = self.request.user
        users = User.objects.visible_to(viewer).with_relationship_to(viewer)
        owner = get_object_or_404(users, username=self.kwargs["username"])
        if owner.is_private and owner != viewer and owner.follow_status != Follow.Status.ACCEPTED:
            raise PermissionDenied("This account is private.")
        return owner

    def get_children(self):
        visible = User.objects.visible_to(self.request.user)
        follows = Follow.objects.filter(status=Follow.Status.ACCEPTED)
        return self.filter_follows(follows, self.get_owner(), visible)


@extend_schema(tags=["Relationships"], summary="List followers")
class FollowersView(ConnectionListView):
    serializer_class = FollowerSerializer

    def filter_follows(self, follows, owner, visible):
        return follows.filter(followed=owner, follower__in=visible).select_related("follower")


@extend_schema(tags=["Relationships"], summary="List who a user follows")
class FollowingView(ConnectionListView):
    serializer_class = FollowingSerializer

    def filter_follows(self, follows, owner, visible):
        return follows.filter(follower=owner, followed__in=visible).select_related("followed")


class PendingRequestsMixin:
    queryset = Follow.objects.all()

    def get_queryset(self):
        if self.request.user.is_anonymous:
            return Follow.objects.none()
        return Follow.objects.filter(
            followed=self.request.user,
            follower__is_active=True,
            status=Follow.Status.PENDING,
        ).select_related("follower", "followed")


@extend_schema(tags=["Relationships"], summary="List requests to follow you")
class FollowRequestListView(PendingRequestsMixin, ListAPIView):
    serializer_class = FollowerSerializer


class FollowRequestView(PendingRequestsMixin, GenericAPIView):
    @extend_schema(
        tags=["Relationships"], summary="Accept a request", request=None, responses={204: None}
    )
    def put(self, request, pk):
        services.accept_request(self.get_object())
        return Response(status=status.HTTP_204_NO_CONTENT)

    @extend_schema(tags=["Relationships"], summary="Decline a request", responses={204: None})
    def delete(self, request, pk):
        services.unfollow(self.get_object().follower, request.user)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["Relationships"], summary="List people you blocked")
class BlockListView(ListAPIView):
    serializer_class = BlockSerializer
    queryset = Block.objects.all()

    def get_queryset(self):
        if self.request.user.is_anonymous:
            return Block.objects.none()
        return Block.objects.filter(blocker=self.request.user).select_related("blocked")


@extend_schema(tags=["Relationships"], summary="People followed by the people you follow")
class SuggestionsView(ListAPIView):
    serializer_class = SuggestionSerializer
    pagination_class = None
    queryset = User.objects.all()

    def get_queryset(self):
        viewer = self.request.user
        if viewer.is_anonymous:
            return User.objects.none()
        followed = Follow.objects.filter(follower=viewer, status=Follow.Status.ACCEPTED)
        return (
            User.objects.visible_to(viewer)
            .filter(
                followers__follower__in=followed.values("followed"),
                followers__status=Follow.Status.ACCEPTED,
            )
            .exclude(pk=viewer.pk)
            .annotate(mutual_count=Count("followers"))
            .exclude(pk__in=Follow.objects.filter(follower=viewer).values("followed"))
            .with_relationship_to(viewer)
            .order_by("-mutual_count", "username")[:20]
        )

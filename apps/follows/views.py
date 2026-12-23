"""
Follow views — follow/unfollow, follow requests, followers/following lists,
and follow suggestions ("people you might know").
"""

from django.contrib.auth import get_user_model
from django.db.models import Count, Exists, OuterRef, Q, Subquery
from rest_framework import status, viewsets
from rest_framework.decorators import action
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from drf_spectacular.utils import extend_schema

from common.exceptions import ConflictError, ResourceNotFound
from common.pagination import StandardPagination
from common.throttling import FollowThrottle

from .models import Follow
from .serializers import (
    FollowerListSerializer,
    FollowingListSerializer,
    FollowRequestSerializer,
    FollowSerializer,
    UserSuggestionSerializer,
)

User = get_user_model()


class FollowViewSet(viewsets.GenericViewSet):
    """
    Follow system — handles following, unfollowing, and follow requests.

    WHY GenericViewSet (not ModelViewSet): We need custom actions
    (follow, unfollow, accept, reject) rather than standard CRUD.
    GenericViewSet gives us the router registration + custom @action
    decorators without imposing CRUD methods we don't need.
    """

    permission_classes = [IsAuthenticated]
    pagination_class = StandardPagination

    def _get_target_user(self):
        """Get the target user from the URL username parameter."""
        username = self.kwargs.get("username")
        try:
            return User.objects.get(username=username, is_active=True)
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

    @extend_schema(summary="Follow a user", tags=["Follows"])
    @action(detail=False, methods=["post"], url_path="follow", throttle_classes=[FollowThrottle])
    def follow(self, request, username=None):
        """
        Follow a user.

        Business logic:
        - If target account is PUBLIC → immediately create 'accepted' follow.
        - If target account is PRIVATE → create 'pending' follow request.
        - Cannot follow yourself.
        - Cannot follow someone twice.
        """
        target = self._get_target_user()

        if target == request.user:
            return Response(
                {"detail": "You cannot follow yourself."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Check if already following or request pending
        existing = Follow.objects.filter(
            follower=request.user, following=target
        ).first()

        if existing:
            if existing.status == "accepted":
                return Response(
                    {"detail": "You are already following this user."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            return Response(
                {"detail": "Follow request already pending."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        # Determine status based on target account privacy
        follow_status = "pending" if target.is_private else "accepted"

        follow = Follow.objects.create(
            follower=request.user,
            following=target,
            status=follow_status,
        )

        message = (
            "Follow request sent." if follow_status == "pending"
            else f"You are now following @{target.username}."
        )

        return Response(
            {
                "detail": message,
                "follow": FollowSerializer(follow, context={"request": request}).data,
            },
            status=status.HTTP_201_CREATED,
        )

    @extend_schema(summary="Unfollow a user", tags=["Follows"])
    @action(detail=False, methods=["delete"], url_path="follow")
    def unfollow(self, request, username=None):
        """
        Unfollow a user or cancel a pending follow request.

        WHY DELETE method on the same URL as follow:
        POST /users/{username}/follow/ → follow
        DELETE /users/{username}/follow/ → unfollow
        This is RESTful — the resource is the 'follow relationship'.
        """
        target = self._get_target_user()

        follow = Follow.objects.filter(
            follower=request.user, following=target
        ).first()

        if not follow:
            return Response(
                {"detail": "You are not following this user."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        follow.delete()
        return Response(
            {"detail": f"Unfollowed @{target.username}."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(summary="List followers", tags=["Follows"])
    @action(detail=False, methods=["get"], url_path="followers")
    def followers(self, request, username=None):
        """Paginated list of a user's followers."""
        target = self._get_target_user()
        follows = (
            Follow.objects.filter(following=target, status="accepted")
            .select_related("follower")
        )
        page = self.paginate_queryset(follows)
        serializer = FollowerListSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    @extend_schema(summary="List following", tags=["Follows"])
    @action(detail=False, methods=["get"], url_path="following")
    def following(self, request, username=None):
        """Paginated list of who a user follows."""
        target = self._get_target_user()
        follows = (
            Follow.objects.filter(follower=target, status="accepted")
            .select_related("following")
        )
        page = self.paginate_queryset(follows)
        serializer = FollowingListSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    @extend_schema(summary="List pending follow requests", tags=["Follows"])
    @action(detail=False, methods=["get"], url_path="follow-requests")
    def follow_requests(self, request, username=None):
        """List pending follow requests for the authenticated user."""
        requests_qs = (
            Follow.objects.filter(following=request.user, status="pending")
            .select_related("follower")
        )
        page = self.paginate_queryset(requests_qs)
        serializer = FollowRequestSerializer(page, many=True, context={"request": request})
        return self.get_paginated_response(serializer.data)

    @extend_schema(summary="Accept follow request", tags=["Follows"])
    @action(detail=False, methods=["post"], url_path=r"follow-requests/(?P<request_id>\d+)/accept")
    def accept_follow_request(self, request, username=None, request_id=None):
        """
        Accept a pending follow request.

        WHY custom @action URL: DRF's @action decorator supports
        url_path customization for nested resource patterns.
        """
        try:
            follow_request = Follow.objects.get(
                id=request_id,
                following=request.user,
                status="pending",
            )
        except Follow.DoesNotExist:
            raise ResourceNotFound("Follow request not found.")

        follow_request.status = "accepted"
        # Signal flag: tells post_save handler this is a pending→accepted transition
        # (prevents double-counting the follow in denormalized counters)
        follow_request._status_changed_to_accepted = True
        follow_request.save(update_fields=["status"])

        return Response(
            {"detail": f"Accepted follow request from @{follow_request.follower.username}."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(summary="Reject follow request", tags=["Follows"])
    @action(detail=False, methods=["post"], url_path=r"follow-requests/(?P<request_id>\d+)/reject")
    def reject_follow_request(self, request, username=None, request_id=None):
        """Reject and delete a pending follow request."""
        try:
            follow_request = Follow.objects.get(
                id=request_id,
                following=request.user,
                status="pending",
            )
        except Follow.DoesNotExist:
            raise ResourceNotFound("Follow request not found.")

        follow_request.delete()
        return Response(
            {"detail": "Follow request rejected."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(summary="Follow suggestions", tags=["Follows"])
    @action(detail=False, methods=["get"], url_path="follow-suggestions")
    def suggestions(self, request, username=None):
        """
        "People you might know" — friends-of-friends algorithm.

        Algorithm:
        1. Find all users that your friends follow (friends-of-friends).
        2. Exclude users you already follow.
        3. Annotate with mutual_followers_count (how many of your friends follow them).
        4. Order by mutual_followers_count DESC.

        WHY .annotate() + .exclude(): Complex ORM queries avoid manual Python
        loops that would be O(n²) and require loading all users into memory.
        """
        # Get IDs of users the current user follows
        following_ids = Follow.objects.filter(
            follower=request.user, status="accepted"
        ).values_list("following_id", flat=True)

        # Find users followed by people you follow (friends-of-friends)
        suggestions = (
            User.objects.filter(
                followers_set__follower_id__in=following_ids,
                followers_set__status="accepted",
                is_active=True,
            )
            .exclude(id=request.user.id)
            .exclude(id__in=following_ids)
            .annotate(
                mutual_followers_count=Count(
                    "followers_set",
                    filter=Q(
                        followers_set__follower_id__in=following_ids,
                        followers_set__status="accepted",
                    ),
                )
            )
            .order_by("-mutual_followers_count")[:20]
        )

        serializer = UserSuggestionSerializer(suggestions, many=True)
        return Response(serializer.data)

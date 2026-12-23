"""
Follow URL routes.
Mounted under /api/v1/users/{username}/
"""

from django.urls import path

from .views import FollowViewSet

follow_actions = FollowViewSet.as_view({
    "post": "follow",
    "delete": "unfollow",
})

followers_list = FollowViewSet.as_view({
    "get": "followers",
})

following_list = FollowViewSet.as_view({
    "get": "following",
})

follow_requests_list = FollowViewSet.as_view({
    "get": "follow_requests",
})

accept_request = FollowViewSet.as_view({
    "post": "accept_follow_request",
})

reject_request = FollowViewSet.as_view({
    "post": "reject_follow_request",
})

suggestions = FollowViewSet.as_view({
    "get": "suggestions",
})

urlpatterns = [
    path("<str:username>/follow/", follow_actions, name="user-follow"),
    path("<str:username>/followers/", followers_list, name="user-followers"),
    path("<str:username>/following/", following_list, name="user-following"),
    path("<str:username>/follow-requests/", follow_requests_list, name="user-follow-requests"),
    path("<str:username>/follow-requests/<int:request_id>/accept/", accept_request, name="follow-request-accept"),
    path("<str:username>/follow-requests/<int:request_id>/reject/", reject_request, name="follow-request-reject"),
    path("<str:username>/follow-suggestions/", suggestions, name="follow-suggestions"),
]

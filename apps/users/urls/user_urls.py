"""
User profile URL routes.
All prefixed with /api/v1/users/
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.follows.urls import urlpatterns as follow_patterns
from apps.posts.views import UserLikedPostsView, UserMediaPostsView, UserPostsViewSet
from apps.users.views import UserViewSet

router = DefaultRouter()
router.register("", UserViewSet, basename="users")

user_posts_router = DefaultRouter()
user_posts_router.register("posts", UserPostsViewSet, basename="user-posts")

urlpatterns = [
    # Follow / follower / following / follow-request endpoints
    path("", include(follow_patterns)),

    # User-specific post feeds
    path("<str:username>/", include(user_posts_router.urls)),
    path("<str:username>/liked-posts/", UserLikedPostsView.as_view(), name="user-liked-posts"),
    path("<str:username>/media-posts/", UserMediaPostsView.as_view(), name="user-media-posts"),

    # User CRUD (must come last -- router catches remaining patterns)
    path("", include(router.urls)),
]

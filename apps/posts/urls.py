"""
Post URL routes.
"""

from django.urls import include, path
from rest_framework.routers import DefaultRouter

from apps.comments.views import PostCommentListCreateView
from apps.likes.urls import post_like_patterns
from .views import (
    PostViewSet,
    UserLikedPostsView,
    UserMediaPostsView,
    UserPostsViewSet,
)

router = DefaultRouter()
router.register("", PostViewSet, basename="posts")

urlpatterns = [
    # Like endpoints for posts (POST toggle + GET list)
    path("", include(post_like_patterns)),

    # Comments on a post
    path("<uuid:post_id>/comments/", PostCommentListCreateView.as_view(), name="post-comments"),

    # Post CRUD + actions (repost, quote, replies)
    path("", include(router.urls)),
]

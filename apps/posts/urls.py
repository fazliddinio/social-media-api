from django.urls import path
from rest_framework.routers import SimpleRouter

from apps.likes.views import PostLikersView, PostLikeView

from .views import PostViewSet

router = SimpleRouter(use_regex_path=False)
router.register("", PostViewSet, basename="post")

urlpatterns = [
    path("<uuid:pk>/like/", PostLikeView.as_view(), name="post-like"),
    path("<uuid:post_id>/likes/", PostLikersView.as_view(), name="post-likers"),
    *router.urls,
]

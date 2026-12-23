from django.urls import path

from . import views

urlpatterns = [
    path("feed/", views.HomeFeedView.as_view(), name="feed"),
    path("feed/explore/", views.ExploreFeedView.as_view(), name="explore"),
    path("hashtags/trending/", views.TrendingHashtagsView.as_view(), name="trending"),
    path("hashtags/<str:name>/posts/", views.HashtagFeedView.as_view(), name="hashtag-posts"),
]

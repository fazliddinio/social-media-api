"""
Feed URL routes.
"""

from django.urls import path

from .views import ExploreFeedView, HashtagFeedView, PersonalizedFeedView

urlpatterns = [
    path("", PersonalizedFeedView.as_view(), name="feed-personalized"),
    path("explore/", ExploreFeedView.as_view(), name="feed-explore"),
    path("hashtags/<str:hashtag>/", HashtagFeedView.as_view(), name="feed-hashtag"),
]

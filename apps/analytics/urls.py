"""
Analytics URL routes.
"""

from django.urls import path

from .views import PersonalAnalyticsView, PostAnalyticsView, TrendingHashtagsView

urlpatterns = [
    path("me/", PersonalAnalyticsView.as_view(), name="analytics-me"),
    path("posts/<uuid:post_id>/", PostAnalyticsView.as_view(), name="analytics-post"),
    path("trending/hashtags/", TrendingHashtagsView.as_view(), name="analytics-trending-hashtags"),
]

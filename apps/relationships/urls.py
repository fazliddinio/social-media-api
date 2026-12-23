from django.urls import path

from . import views

urlpatterns = [
    path("me/blocks/", views.BlockListView.as_view(), name="block-list"),
    path("me/suggestions/", views.SuggestionsView.as_view(), name="suggestions"),
    path("me/follow-requests/", views.FollowRequestListView.as_view(), name="follow-request-list"),
    path("me/follow-requests/<int:pk>/", views.FollowRequestView.as_view(), name="follow-request"),
    path("<str:username>/follow/", views.FollowView.as_view(), name="follow"),
    path("<str:username>/block/", views.BlockView.as_view(), name="block"),
    path("<str:username>/followers/", views.FollowersView.as_view(), name="followers"),
    path("<str:username>/following/", views.FollowingView.as_view(), name="following"),
]

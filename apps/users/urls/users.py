"""Usernames have at least 3 characters, so /users/me/ can never clash with a real profile."""

from django.urls import path

from apps.posts.views import LikedPostsView, MyStatsView, UserPostsView
from apps.users import views

urlpatterns = [
    path("", views.UserListView.as_view(), name="user-list"),
    path("me/", views.MeView.as_view(), name="me"),
    path("me/likes/", LikedPostsView.as_view(), name="my-likes"),
    path("me/stats/", MyStatsView.as_view(), name="my-stats"),
    path("<str:username>/", views.ProfileView.as_view(), name="profile"),
    path("<str:username>/posts/", UserPostsView.as_view(), name="user-posts"),
]

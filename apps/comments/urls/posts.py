from django.urls import path

from apps.comments.views import PostCommentsView

urlpatterns = [
    path("<uuid:post_id>/comments/", PostCommentsView.as_view(), name="post-comments"),
]

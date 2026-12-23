from django.urls import path

from apps.comments.views import CommentRepliesView, CommentView
from apps.likes.views import CommentLikeView

urlpatterns = [
    path("<uuid:pk>/", CommentView.as_view(), name="comment"),
    path("<uuid:pk>/replies/", CommentRepliesView.as_view(), name="comment-replies"),
    path("<uuid:pk>/like/", CommentLikeView.as_view(), name="comment-like"),
]

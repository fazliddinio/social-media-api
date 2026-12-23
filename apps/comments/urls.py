"""
Comment URL routes.
"""

from django.urls import path

from apps.likes.views import CommentLikeToggleView
from .views import CommentDetailView, CommentReplyView, PostCommentListCreateView

urlpatterns = [
    # Comment operations by ID
    path("<uuid:comment_id>/", CommentDetailView.as_view(), name="comment-detail"),
    path("<uuid:comment_id>/replies/", CommentReplyView.as_view(), name="comment-reply"),
    path("<uuid:comment_id>/like/", CommentLikeToggleView.as_view(), name="comment-like"),
]

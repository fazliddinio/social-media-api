"""
Like URL routes — mounted from posts and comments URL configs.
"""

from django.urls import path

from .views import CommentLikeToggleView, PostLikeListView, PostLikeToggleView

# These are included from posts/urls.py and comments/urls.py
post_like_patterns = [
    path("<uuid:post_id>/like/", PostLikeToggleView.as_view(), name="post-like-toggle"),
    path("<uuid:post_id>/likes/", PostLikeListView.as_view(), name="post-likes-list"),
]

comment_like_patterns = [
    path("<uuid:comment_id>/like/", CommentLikeToggleView.as_view(), name="comment-like-toggle"),
]

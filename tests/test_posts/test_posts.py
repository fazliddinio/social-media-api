"""
Post CRUD, likes, comments, and follow endpoint tests.
"""

import pytest
from django.urls import reverse
from rest_framework import status

from tests.factories import (
    CommentFactory,
    FollowFactory,
    LikeFactory,
    PostFactory,
    UserFactory,
)

pytestmark = pytest.mark.django_db


# ═══════════════════════════════════════════════════════
# POST CRUD
# ═══════════════════════════════════════════════════════


class TestPostCRUD:
    """Tests for PostViewSet — create, list, retrieve, update, delete."""

    def test_list_posts(self, auth_client):
        """GET /api/v1/posts/ returns paginated public posts."""
        PostFactory.create_batch(5, visibility="public")
        resp = auth_client.get(reverse("posts-list"))
        assert resp.status_code == status.HTTP_200_OK

    def test_list_posts_unauthenticated(self, api_client):
        """Public posts are visible without authentication."""
        PostFactory.create_batch(3, visibility="public")
        resp = api_client.get(reverse("posts-list"))
        assert resp.status_code == status.HTTP_200_OK

    def test_create_post(self, auth_client, user):
        """POST /api/v1/posts/ creates a new post."""
        resp = auth_client.post(
            reverse("posts-list"),
            {"content": "Hello, world! #firstpost", "visibility": "public"},
            format="json",
        )
        assert resp.status_code == status.HTTP_201_CREATED
        user.refresh_from_db()
        # posts_count is incremented via signal
        assert user.posts_count >= 1

    def test_create_post_unauthenticated(self, api_client):
        """Unauthenticated users cannot create posts."""
        resp = api_client.post(
            reverse("posts-list"),
            {"content": "Should fail"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_retrieve_post(self, auth_client, post):
        """GET /api/v1/posts/{id}/ returns post details."""
        url = reverse("posts-detail", kwargs={"id": post.id})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

    def test_update_own_post(self, auth_client, post):
        """PATCH own post updates content."""
        url = reverse("posts-detail", kwargs={"id": post.id})
        resp = auth_client.patch(url, {"content": "Updated content"}, format="json")
        assert resp.status_code == status.HTTP_200_OK

    def test_cannot_update_other_post(self, auth_client, other_post):
        """PATCH another user's post returns 403."""
        url = reverse("posts-detail", kwargs={"id": other_post.id})
        resp = auth_client.patch(url, {"content": "Hacked!"}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN

    def test_soft_delete_post(self, auth_client, post):
        """DELETE soft-deletes the post (is_deleted=True)."""
        url = reverse("posts-detail", kwargs={"id": post.id})
        resp = auth_client.delete(url)
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        post.refresh_from_db()
        assert post.is_deleted is True

    def test_followers_only_post_hidden_from_non_follower(self, api_client, other_user):
        """Followers-only posts are not visible in public list."""
        PostFactory(author=other_user, visibility="followers_only")
        resp = api_client.get(reverse("posts-list"))
        assert resp.status_code == status.HTTP_200_OK
        # The post should not appear in the unauthenticated list
        data = resp.data.get("data", resp.data)
        results = data.get("results", data) if isinstance(data, dict) else data
        assert len(results) == 0


# ═══════════════════════════════════════════════════════
# REPOST & QUOTE
# ═══════════════════════════════════════════════════════


class TestRepost:
    """Tests for repost and quote-repost actions."""

    def test_repost(self, auth_client, other_post):
        """POST /api/v1/posts/{id}/repost/ creates a repost."""
        url = reverse("posts-repost", kwargs={"id": other_post.id})
        resp = auth_client.post(url)
        assert resp.status_code == status.HTTP_201_CREATED

    def test_cannot_repost_own_post(self, auth_client, post):
        """Users cannot repost their own posts."""
        url = reverse("posts-repost", kwargs={"id": post.id})
        resp = auth_client.post(url)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_duplicate_repost_prevented(self, auth_client, other_post):
        """Users cannot repost the same post twice."""
        url = reverse("posts-repost", kwargs={"id": other_post.id})
        auth_client.post(url)
        resp = auth_client.post(url)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_quote_repost(self, auth_client, other_post):
        """POST /api/v1/posts/{id}/quote/ creates a quote-repost."""
        url = reverse("posts-quote", kwargs={"id": other_post.id})
        resp = auth_client.post(url, {"content": "Great post!"}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED


# ═══════════════════════════════════════════════════════
# LIKES
# ═══════════════════════════════════════════════════════


class TestPostLikes:
    """Tests for the like toggle on posts."""

    def test_like_post(self, auth_client, other_post):
        """POST /api/v1/posts/{id}/like/ creates a like."""
        url = reverse("post-like-toggle", kwargs={"post_id": other_post.id})
        resp = auth_client.post(url)
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED)
        other_post.refresh_from_db()
        assert other_post.like_count == 1

    def test_unlike_post(self, auth_client, other_post):
        """Toggling like twice removes the like."""
        url = reverse("post-like-toggle", kwargs={"post_id": other_post.id})
        auth_client.post(url)  # like
        resp = auth_client.post(url)  # unlike
        assert resp.status_code == status.HTTP_200_OK
        other_post.refresh_from_db()
        assert other_post.like_count == 0

    def test_like_requires_auth(self, api_client, post):
        """Liking a post requires authentication."""
        url = reverse("post-like-toggle", kwargs={"post_id": post.id})
        resp = api_client.post(url)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_list_post_likes(self, auth_client, post, other_user):
        """GET /api/v1/posts/{id}/likes/ returns list of users who liked."""
        LikeFactory(user=other_user, content_object=post)
        url = reverse("post-likes-list", kwargs={"post_id": post.id})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK


# ═══════════════════════════════════════════════════════
# COMMENTS
# ═══════════════════════════════════════════════════════


class TestComments:
    """Tests for comment CRUD and replies."""

    def test_create_comment(self, auth_client, other_post):
        """POST /api/v1/posts/{id}/comments/ creates a comment."""
        url = reverse("post-comments", kwargs={"post_id": other_post.id})
        resp = auth_client.post(url, {"content": "Nice post!"}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED
        other_post.refresh_from_db()
        assert other_post.comment_count == 1

    def test_list_comments(self, auth_client, post):
        """GET /api/v1/posts/{id}/comments/ returns comments."""
        CommentFactory.create_batch(3, post=post)
        url = reverse("post-comments", kwargs={"post_id": post.id})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

    def test_comment_requires_auth(self, api_client, post):
        """Creating a comment requires authentication."""
        url = reverse("post-comments", kwargs={"post_id": post.id})
        resp = api_client.post(url, {"content": "Anon comment"}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_reply_to_comment(self, auth_client, comment):
        """POST /api/v1/comments/{id}/replies/ creates a nested reply."""
        url = reverse("comment-reply", kwargs={"comment_id": comment.id})
        resp = auth_client.post(url, {"content": "Great point!"}, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

    def test_soft_delete_comment(self, auth_client, user):
        """DELETE soft-deletes the comment."""
        comment = CommentFactory(author=user)
        url = reverse("comment-detail", kwargs={"comment_id": comment.id})
        resp = auth_client.delete(url)
        assert resp.status_code == status.HTTP_204_NO_CONTENT
        comment.refresh_from_db()
        assert comment.is_deleted is True


# ═══════════════════════════════════════════════════════
# FOLLOWS
# ═══════════════════════════════════════════════════════


class TestFollows:
    """Tests for follow/unfollow endpoints."""

    def test_follow_user(self, auth_client, other_user):
        """POST /api/v1/users/{username}/follow/ creates a follow."""
        url = reverse("user-follow", kwargs={"username": other_user.username})
        resp = auth_client.post(url)
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED)

    def test_unfollow_user(self, auth_client, other_user, follow):
        """DELETE /api/v1/users/{username}/follow/ removes a follow."""
        url = reverse("user-follow", kwargs={"username": other_user.username})
        resp = auth_client.delete(url)
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_204_NO_CONTENT)

    def test_cannot_follow_self(self, auth_client, user):
        """Users cannot follow themselves."""
        url = reverse("user-follow", kwargs={"username": user.username})
        resp = auth_client.post(url)
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_follow_private_user_creates_pending(self, auth_client, private_user):
        """Following a private user creates a pending follow request."""
        url = reverse("user-follow", kwargs={"username": private_user.username})
        resp = auth_client.post(url)
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_201_CREATED)

    def test_list_followers(self, auth_client, user, other_user):
        """GET /api/v1/users/{username}/followers/ returns follower list."""
        FollowFactory(follower=other_user, following=user)
        url = reverse("user-followers", kwargs={"username": user.username})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

    def test_list_following(self, auth_client, user, other_user, follow):
        """GET /api/v1/users/{username}/following/ returns following list."""
        url = reverse("user-following", kwargs={"username": user.username})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

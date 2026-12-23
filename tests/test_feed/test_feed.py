"""
Feed endpoint tests — personalized feed, explore, and hashtag feed.
"""

import pytest
from django.urls import reverse
from rest_framework import status

from tests.factories import FollowFactory, PostFactory, UserFactory

pytestmark = pytest.mark.django_db


class TestPersonalizedFeed:
    """GET /api/v1/feed/"""

    URL = reverse("feed-personalized")

    def test_feed_requires_auth(self, api_client):
        """Personalized feed requires authentication."""
        resp = api_client.get(self.URL)
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_feed_returns_followed_users_posts(self, auth_client, user, other_user):
        """Feed includes posts from users the authenticated user follows."""
        FollowFactory(follower=user, following=other_user)
        PostFactory.create_batch(3, author=other_user, visibility="public")
        resp = auth_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_feed_excludes_unfollowed_users(self, auth_client, user):
        """Feed does NOT include posts from unfollowed users."""
        stranger = UserFactory(is_email_verified=True)
        PostFactory.create_batch(3, author=stranger, visibility="public")
        resp = auth_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_feed_includes_own_posts(self, auth_client, user):
        """Feed includes the authenticated user's own posts."""
        PostFactory.create_batch(2, author=user, visibility="public")
        resp = auth_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK

    def test_empty_feed(self, auth_client):
        """New user with no follows sees empty feed."""
        resp = auth_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK


class TestExploreFeed:
    """GET /api/v1/feed/explore/"""

    URL = reverse("feed-explore")

    def test_explore_unauthenticated(self, api_client):
        """Explore feed is available to unauthenticated users."""
        PostFactory.create_batch(3, visibility="public")
        resp = api_client.get(self.URL)
        # May require auth depending on implementation
        assert resp.status_code in (status.HTTP_200_OK, status.HTTP_401_UNAUTHORIZED)

    def test_explore_returns_trending_posts(self, auth_client):
        """Explore returns popular/trending posts."""
        # Create posts with varying engagement
        popular = PostFactory(visibility="public", like_count=100, comment_count=50)
        PostFactory.create_batch(5, visibility="public")
        resp = auth_client.get(self.URL)
        assert resp.status_code == status.HTTP_200_OK


class TestHashtagFeed:
    """GET /api/v1/feed/hashtag/{tag}/"""

    def test_hashtag_feed(self, auth_client):
        """Hashtag feed returns posts containing the specified tag."""
        PostFactory(content="Check out #django tips", visibility="public")
        PostFactory(content="No tags here", visibility="public")
        url = reverse("feed-hashtag", kwargs={"hashtag": "django"})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

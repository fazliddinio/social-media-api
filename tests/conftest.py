"""
Pytest configuration and shared fixtures.

WHY conftest.py at root: pytest discovers fixtures hierarchically.
Placing common fixtures here makes them available to ALL test modules
without explicit imports, following pytest best practices.
"""

import pytest
from django.contrib.contenttypes.models import ContentType
from rest_framework.test import APIClient

from tests.factories import (
    CommentFactory,
    FollowFactory,
    PostFactory,
    UserFactory,
)


# ── Fixtures ─────────────────────────────────────────


@pytest.fixture
def api_client():
    """Unauthenticated REST framework test client."""
    return APIClient()


@pytest.fixture
def user(db):
    """A single verified, active user."""
    return UserFactory(is_email_verified=True)


@pytest.fixture
def other_user(db):
    """A second verified user for relationship tests."""
    return UserFactory(is_email_verified=True)


@pytest.fixture
def private_user(db):
    """A private-account user for follow-request tests."""
    return UserFactory(is_email_verified=True, is_private=True)


@pytest.fixture
def auth_client(api_client, user):
    """
    API client authenticated as `user` via JWT.
    Uses force_authenticate which bypasses actual token generation,
    keeping tests fast and focused on business logic.
    """
    api_client.force_authenticate(user=user)
    return api_client


@pytest.fixture
def other_auth_client(api_client, other_user):
    """API client authenticated as `other_user`."""
    client = APIClient()
    client.force_authenticate(user=other_user)
    return client


@pytest.fixture
def post(user):
    """A single post by `user`."""
    return PostFactory(author=user)


@pytest.fixture
def other_post(other_user):
    """A post by `other_user`."""
    return PostFactory(author=other_user)


@pytest.fixture
def comment(user, post):
    """A top-level comment on `post` by `user`."""
    return CommentFactory(author=user, post=post)


@pytest.fixture
def follow(user, other_user):
    """An accepted follow relationship: user → other_user."""
    return FollowFactory(follower=user, following=other_user)


@pytest.fixture
def post_content_type(db):
    """ContentType for the Post model — needed for generic-relation tests."""
    return ContentType.objects.get(app_label="posts", model="post")


@pytest.fixture
def comment_content_type(db):
    """ContentType for the Comment model."""
    return ContentType.objects.get(app_label="comments", model="comment")

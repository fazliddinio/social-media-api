"""
User profile and model tests.
"""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status

from tests.factories import UserFactory

User = get_user_model()

pytestmark = pytest.mark.django_db


# ═══════════════════════════════════════════════════════
# USER MODEL
# ═══════════════════════════════════════════════════════


class TestUserModel:
    """Tests for the CustomUser model."""

    def test_create_user(self):
        """create_user() hashes password and sets defaults."""
        user = User.objects.create_user(
            email="model@example.com",
            username="modeluser",
            password="testpass123",
        )
        assert user.email == "model@example.com"
        assert user.check_password("testpass123")
        assert user.is_active is True
        assert user.is_staff is False
        assert user.is_superuser is False

    def test_create_superuser(self):
        """create_superuser() sets is_staff and is_superuser."""
        admin = User.objects.create_superuser(
            email="admin@example.com",
            username="admin",
            password="adminpass123",
        )
        assert admin.is_staff is True
        assert admin.is_superuser is True
        assert admin.is_email_verified is True

    def test_email_required(self):
        """Missing email raises ValueError."""
        with pytest.raises(ValueError, match="Email"):
            User.objects.create_user(email="", username="nomail", password="test12345")

    def test_username_required(self):
        """Missing username raises ValueError."""
        with pytest.raises(ValueError, match="Username"):
            User.objects.create_user(email="test@example.com", username="", password="test12345")

    def test_str_representation(self):
        """__str__ returns @username."""
        user = UserFactory()
        assert str(user).startswith("@")

    def test_full_display_name_fallback(self):
        """full_display_name falls back to username when display_name is empty."""
        user = UserFactory(display_name="")
        assert user.full_display_name == user.username

    def test_uuid_primary_key(self):
        """User PK is a UUID, not an auto-incrementing integer."""
        user = UserFactory()
        assert len(str(user.id)) == 36  # UUID4 string length with hyphens

    def test_denormalized_counters_default(self):
        """New users start with zero counters."""
        user = UserFactory()
        assert user.followers_count == 0
        assert user.following_count == 0
        assert user.posts_count == 0


# ═══════════════════════════════════════════════════════
# USER VIEWSET (PROFILE CRUD)
# ═══════════════════════════════════════════════════════


class TestUserViewSet:
    """Tests for user profile endpoints."""

    def test_list_users(self, auth_client):
        """GET /api/v1/users/ returns a paginated list."""
        UserFactory.create_batch(3, is_email_verified=True)
        resp = auth_client.get(reverse("users-list"))
        assert resp.status_code == status.HTTP_200_OK

    def test_retrieve_user(self, auth_client, other_user):
        """GET /api/v1/users/{username}/ returns the profile."""
        url = reverse("users-detail", kwargs={"username": other_user.username})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_200_OK

    def test_retrieve_nonexistent_user(self, auth_client):
        """GET /api/v1/users/nonexistent/ returns 404."""
        url = reverse("users-detail", kwargs={"username": "nonexistent"})
        resp = auth_client.get(url)
        assert resp.status_code == status.HTTP_404_NOT_FOUND

    def test_update_own_profile(self, auth_client, user):
        """PATCH own profile returns 200 and updates fields."""
        url = reverse("users-detail", kwargs={"username": user.username})
        resp = auth_client.patch(url, {"bio": "Updated bio"}, format="json")
        assert resp.status_code == status.HTTP_200_OK
        user.refresh_from_db()
        assert user.bio == "Updated bio"

    def test_cannot_update_other_profile(self, auth_client, other_user):
        """PATCH another user's profile returns 403."""
        url = reverse("users-detail", kwargs={"username": other_user.username})
        resp = auth_client.patch(url, {"bio": "Hacked!"}, format="json")
        assert resp.status_code == status.HTTP_403_FORBIDDEN


# ═══════════════════════════════════════════════════════
# BLOCK MODEL
# ═══════════════════════════════════════════════════════


class TestBlockModel:
    """Tests for the Block model constraints."""

    def test_block_creation(self, user, other_user):
        from apps.users.models import Block

        block = Block.objects.create(blocker=user, blocked=other_user)
        assert block.blocker == user
        assert block.blocked == other_user

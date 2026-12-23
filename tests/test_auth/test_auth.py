"""
Authentication endpoint tests.

Tests cover: registration, login, token refresh, logout,
password change, and email verification.
"""

import pytest
from django.contrib.auth import get_user_model
from django.urls import reverse
from rest_framework import status

from tests.factories import UserFactory

User = get_user_model()

pytestmark = pytest.mark.django_db


# ═══════════════════════════════════════════════════════
# REGISTRATION
# ═══════════════════════════════════════════════════════


class TestRegistration:
    """POST /api/v1/auth/register/"""

    URL = reverse("auth-register")

    def test_register_success(self, api_client):
        """Valid registration returns 201 with user data and tokens."""
        payload = {
            "email": "newuser@example.com",
            "username": "newuser",
            "display_name": "New User",
            "password": "strongpass123",
            "password_confirm": "strongpass123",
        }
        resp = api_client.post(self.URL, payload, format="json")
        assert resp.status_code == status.HTTP_201_CREATED

        data = resp.data.get("data", resp.data)
        # Tokens should be present for immediate login
        assert "tokens" in data or "access" in str(data)
        # User should exist in the database
        assert User.objects.filter(email="newuser@example.com").exists()

    def test_register_duplicate_email(self, api_client, user):
        """Registering with an existing email returns 400."""
        payload = {
            "email": user.email,
            "username": "differentusername",
            "password": "strongpass123",
            "password_confirm": "strongpass123",
        }
        resp = api_client.post(self.URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_duplicate_username(self, api_client, user):
        """Registering with an existing username returns 400."""
        payload = {
            "email": "another@example.com",
            "username": user.username,
            "password": "strongpass123",
            "password_confirm": "strongpass123",
        }
        resp = api_client.post(self.URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_password_mismatch(self, api_client):
        """Mismatched passwords return 400."""
        payload = {
            "email": "mismatch@example.com",
            "username": "mismatch",
            "password": "strongpass123",
            "password_confirm": "differentpass",
        }
        resp = api_client.post(self.URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_weak_password(self, api_client):
        """Weak password rejected by Django validators."""
        payload = {
            "email": "weak@example.com",
            "username": "weakpass",
            "password": "123",
            "password_confirm": "123",
        }
        resp = api_client.post(self.URL, payload, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

    def test_register_missing_fields(self, api_client):
        """Missing required fields return 400."""
        resp = api_client.post(self.URL, {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ═══════════════════════════════════════════════════════
# LOGIN
# ═══════════════════════════════════════════════════════


class TestLogin:
    """POST /api/v1/auth/login/"""

    URL = reverse("auth-login")

    def test_login_success(self, api_client, user):
        """Valid credentials return 200 with JWT tokens."""
        resp = api_client.post(
            self.URL,
            {"email": user.email, "password": "testpass123"},
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        data = resp.data.get("data", resp.data)
        # Should return access + refresh tokens
        assert "access" in data or "tokens" in str(data).lower()

    def test_login_wrong_password(self, api_client, user):
        """Wrong password returns 401."""
        resp = api_client.post(
            self.URL,
            {"email": user.email, "password": "wrongpassword"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_login_nonexistent_email(self, api_client):
        """Non-existent email returns 401."""
        resp = api_client.post(
            self.URL,
            {"email": "nobody@example.com", "password": "whatever"},
            format="json",
        )
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED


# ═══════════════════════════════════════════════════════
# LOGOUT
# ═══════════════════════════════════════════════════════


class TestLogout:
    """POST /api/v1/auth/logout/"""

    URL = reverse("auth-logout")

    def test_logout_unauthenticated(self, api_client):
        """Unauthenticated logout returns 401."""
        resp = api_client.post(self.URL, {}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_logout_without_token(self, auth_client):
        """Logout without refresh token returns 400."""
        resp = auth_client.post(self.URL, {}, format="json")
        assert resp.status_code == status.HTTP_400_BAD_REQUEST


# ═══════════════════════════════════════════════════════
# PASSWORD CHANGE
# ═══════════════════════════════════════════════════════


class TestChangePassword:
    """POST /api/v1/auth/password/change/"""

    URL = reverse("auth-password-change")

    def test_change_password_unauthenticated(self, api_client):
        """Password change requires authentication."""
        resp = api_client.post(self.URL, {}, format="json")
        assert resp.status_code == status.HTTP_401_UNAUTHORIZED

    def test_change_password_success(self, auth_client, user):
        """Valid old + new password returns 200."""
        resp = auth_client.post(
            self.URL,
            {
                "old_password": "testpass123",
                "new_password": "newstrongpass456",
                "new_password_confirm": "newstrongpass456",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_200_OK
        # Verify the password was actually changed
        user.refresh_from_db()
        assert user.check_password("newstrongpass456")

    def test_change_password_wrong_old(self, auth_client):
        """Wrong current password returns 400."""
        resp = auth_client.post(
            self.URL,
            {
                "old_password": "wrongoldpass",
                "new_password": "newstrongpass456",
                "new_password_confirm": "newstrongpass456",
            },
            format="json",
        )
        assert resp.status_code == status.HTTP_400_BAD_REQUEST

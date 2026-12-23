import re

import pytest
from django.core import mail
from rest_framework.test import APIClient

from apps.users.tokens import make_email_token, make_reset_token

from .conftest import PASSWORD

NEW_PASSWORD = "a-different-passphrase"

pytestmark = pytest.mark.django_db


def login(email="alice@example.com", password=PASSWORD):
    return APIClient().post("/api/v1/auth/login/", {"email": email, "password": password})


def with_token(access):
    client = APIClient()
    client.credentials(HTTP_AUTHORIZATION=f"Bearer {access}")
    return client


def test_register_verify_and_log_in(api, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        response = api().post(
            "/api/v1/auth/register/",
            {"email": "New@Example.com", "username": "New_User", "password": PASSWORD},
        )
    assert response.status_code == 201
    assert response.data["email"] == "new@example.com"
    assert response.data["username"] == "new_user"
    assert "password" not in response.data

    token = re.search(r"token=(\S+)", mail.outbox[0].body)[1]
    assert api().post("/api/v1/auth/email/verify/", {"token": token}).status_code == 204

    tokens = login("NEW@example.com").data
    me = with_token(tokens["access"]).get("/api/v1/users/me/")
    assert me.data["email_verified"] is True


@pytest.mark.parametrize(
    ("change", "field"),
    [
        ({"email": "ALICE@example.com"}, "email"),
        ({"username": "Alice"}, "username"),
        ({"username": "me"}, "username"),
        ({"username": "no spaces"}, "username"),
        ({"username": "half_ok!"}, "username"),
        ({"password": "12345678"}, "password"),
        ({"password": "someone_new"}, "password"),
    ],
)
def test_register_rejects_bad_input(api, alice, change, field):
    data = {"email": "new@example.com", "username": "someone_new", "password": PASSWORD}
    response = api().post("/api/v1/auth/register/", {**data, **change})
    assert response.status_code == 400
    assert field in response.data


def test_wrong_password_and_inactive_account_cannot_log_in(alice, make_user):
    make_user("ghost", is_active=False)
    assert login(password="wrong").status_code == 401
    assert login("ghost@example.com").status_code == 401


def test_a_refresh_token_works_once(api, alice):
    refresh = login().data["refresh"]
    assert api().post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code == 200
    assert api().post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code == 401


def test_logout_revokes_the_refresh_token(api, alice):
    refresh = login().data["refresh"]
    assert api().post("/api/v1/auth/logout/", {"refresh": refresh}).status_code == 200
    assert api().post("/api/v1/auth/refresh/", {"refresh": refresh}).status_code == 401


def test_changing_the_password_ends_every_session(api, alice):
    phone, laptop = login().data, login().data
    response = with_token(laptop["access"]).post(
        "/api/v1/auth/password/", {"current_password": PASSWORD, "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 204

    assert with_token(phone["access"]).get("/api/v1/users/me/").status_code == 401
    refreshed = api().post("/api/v1/auth/refresh/", {"refresh": phone["refresh"]})
    assert refreshed.status_code == 401
    assert login(password=NEW_PASSWORD).status_code == 200


def test_changing_the_password_needs_the_current_one(api, alice):
    response = api(alice).post(
        "/api/v1/auth/password/", {"current_password": "nope", "new_password": NEW_PASSWORD}
    )
    assert response.status_code == 400
    assert "current_password" in response.data


def test_password_reset_link_works_once(api, alice, django_capture_on_commit_callbacks):
    with django_capture_on_commit_callbacks(execute=True):
        api().post("/api/v1/auth/password/reset/", {"email": "Alice@example.com"})
    user, token = re.search(r"user=(\S+)&token=(\S+)", mail.outbox[0].body).groups()
    data = {"user": user, "token": token, "new_password": NEW_PASSWORD}

    assert api().post("/api/v1/auth/password/reset/confirm/", data).status_code == 204
    assert login(password=NEW_PASSWORD).status_code == 200
    assert api().post("/api/v1/auth/password/reset/confirm/", data).status_code == 400


def test_password_reset_does_not_reveal_who_has_an_account(
    api, alice, django_capture_on_commit_callbacks
):
    with django_capture_on_commit_callbacks(execute=True):
        known = api().post("/api/v1/auth/password/reset/", {"email": "alice@example.com"})
        unknown = api().post("/api/v1/auth/password/reset/", {"email": "nobody@example.com"})
    assert (known.status_code, known.data) == (unknown.status_code, unknown.data)
    assert len(mail.outbox) == 1


def test_tokens_cannot_be_used_for_something_else(api, alice, bob):
    reset = {"new_password": NEW_PASSWORD}
    confirm = "/api/v1/auth/password/reset/confirm/"
    email_token, bobs_token = make_email_token(alice), make_reset_token(bob)
    for user, token in [(alice.pk, email_token), (alice.pk, bobs_token), ("junk", "junk")]:
        response = api().post(confirm, {**reset, "user": str(user), "token": token})
        assert response.status_code == 400
    verify = api().post("/api/v1/auth/email/verify/", {"token": make_reset_token(alice)})
    assert verify.status_code == 400


def test_password_guessing_is_rate_limited(alice):
    codes = [login(password="wrong").status_code for _ in range(11)]
    assert codes == [401] * 10 + [429]

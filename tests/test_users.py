import pytest
from PIL import Image

from apps.posts.models import Post
from apps.users.models import User

pytestmark = pytest.mark.django_db


def test_profiles_never_show_the_email(api, alice, bob):
    for viewer in (None, bob, alice):
        response = api(viewer).get("/api/v1/users/alice/")
        assert response.status_code == 200
        assert "email" not in response.data


def test_you_can_edit_your_profile_but_not_protected_fields(api, alice):
    response = api(alice).patch(
        "/api/v1/users/me/",
        {
            "bio": "Hi!",
            "email": "new@example.com",
            "username": "root",
            "email_verified": True,
            "followers_count": 999,
            "is_staff": True,
        },
    )
    assert response.status_code == 200
    alice.refresh_from_db()
    assert alice.bio == "Hi!"
    assert (alice.email, alice.username) == ("alice@example.com", "alice")
    assert (alice.email_verified, alice.followers_count, alice.is_staff) == (False, 0, False)


def test_users_cannot_be_created_outside_registration(api, alice):
    assert api(alice).post("/api/v1/users/", {}).status_code == 405
    assert User.objects.count() == 1


def test_avatar_is_stored_without_location_data(api, alice, make_image):
    exif = Image.Exif()
    exif.get_ifd(0x8825)[1] = "N"  # GPS block
    exif[0x010F] = "PhoneMaker"
    photo = make_image("home-address.jpg", exif=exif)
    assert Image.open(photo).getexif()
    photo.seek(0)

    response = api(alice).patch("/api/v1/users/me/", {"avatar": photo}, format="multipart")
    assert response.status_code == 200
    alice.refresh_from_db()
    assert "home-address" not in alice.avatar.name
    assert not Image.open(alice.avatar).getexif()


def test_a_new_avatar_replaces_the_old_file(
    api, alice, make_image, django_capture_on_commit_callbacks
):
    for _ in range(2):
        with django_capture_on_commit_callbacks(execute=True):
            api(alice).patch("/api/v1/users/me/", {"avatar": make_image()}, format="multipart")
        alice.refresh_from_db()
    _, files = alice.avatar.storage.listdir("avatars")
    assert files == [alice.avatar.name.removeprefix("avatars/")]


def test_deactivating_hides_the_account_and_its_posts(api, alice, bob, make_post):
    post = make_post()
    assert api(alice).delete("/api/v1/users/me/").status_code == 204
    assert api(bob).get("/api/v1/users/alice/").status_code == 404
    assert api(bob).get(f"/api/v1/posts/{post.pk}/").status_code == 404
    assert Post.objects.filter(pk=post.pk).exists()


def test_search_finds_people_by_name(api, alice, bob):
    response = api().get("/api/v1/users/?search=ali")
    assert [user["username"] for user in response.data["results"]] == ["alice"]

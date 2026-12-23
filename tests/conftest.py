import io
import itertools

import pytest
from django.contrib.auth import get_user_model
from django.core.cache import cache
from django.core.files.uploadedfile import SimpleUploadedFile
from PIL import Image
from rest_framework.test import APIClient

from apps.posts.services import create_post
from apps.relationships import services as relationships

PASSWORD = "correct-horse-battery"
numbers = itertools.count(1)


@pytest.fixture(autouse=True)
def isolated(settings, tmp_path):
    """Rate limits live in the cache and uploads on disk. Neither may leak between tests."""
    settings.MEDIA_ROOT = str(tmp_path)
    cache.clear()


@pytest.fixture
def make_user(db):
    def make(username=None, **extra):
        username = username or f"user{next(numbers)}"
        return get_user_model().objects.create_user(
            f"{username}@example.com", username, PASSWORD, **extra
        )

    return make


@pytest.fixture
def alice(make_user):
    return make_user("alice")


@pytest.fixture
def bob(make_user):
    return make_user("bob")


@pytest.fixture
def make_post(alice):
    def make(content="hello", author=None, **extra):
        return create_post(author or alice, content, **extra)

    return make


@pytest.fixture
def api():
    """api() is a visitor; api(user) is that user, already logged in."""

    def client(user=None):
        client = APIClient()
        if user:
            client.force_authenticate(user)
        return client

    return client


@pytest.fixture
def befriend():
    """Make one user an accepted follower of another, even when the account is private."""

    def befriend(follower, followed):
        follow = relationships.follow(follower, followed)
        relationships.accept_request(follow)

    return befriend


@pytest.fixture
def make_image():
    def make(name="photo.jpg", image_format="JPEG", size=(40, 20), **save_options):
        output = io.BytesIO()
        Image.new("RGB", size, "teal").save(output, image_format, **save_options)
        return SimpleUploadedFile(name, output.getvalue(), f"image/{image_format.lower()}")

    return make

import pytest
from django.core.management import call_command

from apps.posts.models import Post
from apps.users.models import User


@pytest.mark.django_db
def test_health(client):
    assert client.get("/healthz/").json() == {"status": "ok"}


@pytest.mark.django_db
def test_docs_and_schema_load(client):
    assert client.get("/api/docs/").status_code == 200
    assert client.get("/api/schema/").status_code == 200


def test_the_api_schema_has_no_gaps():
    call_command("spectacular", "--validate", "--fail-on-warn", "--file", "/dev/null")


@pytest.mark.django_db
def test_models_and_migrations_match():
    call_command("makemigrations", "--check", "--dry-run")


@pytest.mark.django_db
def test_seed_creates_a_consistent_network():
    call_command("seed", "--users", "6", "--posts", "12")
    assert User.objects.count() == 6
    assert Post.objects.count() >= 12
    for post in Post.objects.all():
        assert post.like_count == post.likes.count()
        assert post.comment_count == post.comments.count()
    for user in User.objects.all():
        assert user.followers_count == user.followers.filter(status="accepted").count()

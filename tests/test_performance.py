"""Lists must cost the same number of queries however long they are."""

import pytest
from django.db import connection
from django.test.utils import CaptureQueriesContext

pytestmark = pytest.mark.django_db


@pytest.fixture
def fill(api, alice, bob, make_user, make_post, make_image, befriend):
    befriend(bob, alice)

    def fill():
        fan = make_user()
        befriend(fan, alice)
        befriend(fan, bob)
        post = make_post("#tag", images=[make_image()])
        client = api(fan)
        client.put(f"/api/v1/posts/{post.pk}/like/")
        client.put(f"/api/v1/posts/{post.pk}/repost/")
        client.post("/api/v1/posts/", {"content": "wow", "repost_of": str(post.pk)})
        comment = client.post(f"/api/v1/posts/{post.pk}/comments/", {"content": "hi"}).data["id"]
        client.post(f"/api/v1/comments/{comment}/replies/", {"content": "more"})
        return post

    return fill


@pytest.mark.parametrize(
    "url",
    [
        "/api/v1/posts/",
        "/api/v1/feed/",
        "/api/v1/feed/explore/",
        "/api/v1/hashtags/tag/posts/",
        "/api/v1/users/",
        "/api/v1/users/alice/posts/",
        "/api/v1/users/alice/followers/",
        "/api/v1/notifications/",
        "/api/v1/posts/{post}/comments/",
        "/api/v1/posts/{post}/likes/",
    ],
)
def test_query_count_does_not_grow_with_the_list(api, alice, fill, url):
    url = url.format(post=fill().pk)

    def cost():
        with CaptureQueriesContext(
            connection,
        ) as queries:
            response = api(alice).get(url)
        assert response.data["results"]
        return len(queries)

    before = cost()
    for _ in range(4):
        fill()
    assert cost() == before <= 6

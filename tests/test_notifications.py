import pytest
from django.core import mail

from apps.notifications.tasks import send_daily_digests

pytestmark = pytest.mark.django_db


def test_each_action_tells_the_right_person(api, alice, bob, make_post):
    post, client = make_post(), api(bob)
    client.put(f"/api/v1/posts/{post.pk}/like/")
    client.put(f"/api/v1/posts/{post.pk}/repost/")
    client.post("/api/v1/posts/", {"content": "nice", "repost_of": str(post.pk)})
    comment = client.post(f"/api/v1/posts/{post.pk}/comments/", {"content": "hi"}).data["id"]
    client.put("/api/v1/users/alice/follow/")
    api(alice).post(f"/api/v1/comments/{comment}/replies/", {"content": "thanks"})

    kinds = [row["kind"] for row in api(alice).get("/api/v1/notifications/").data["results"]]
    assert kinds == ["follow", "comment", "quote", "repost", "like"]
    kinds = [row["kind"] for row in client.get("/api/v1/notifications/").data["results"]]
    assert kinds == ["reply"]


def test_you_are_not_notified_about_yourself(api, alice, make_post):
    post = make_post("note to @alice")
    api(alice).put(f"/api/v1/posts/{post.pk}/like/")
    api(alice).post(f"/api/v1/posts/{post.pk}/comments/", {"content": "me"})
    assert api(alice).get("/api/v1/notifications/").data["results"] == []


def test_marking_as_read(api, alice, bob, make_post):
    for _ in range(3):
        api(bob).put(f"/api/v1/posts/{make_post().pk}/like/")
    client = api(alice)
    first = client.get("/api/v1/notifications/").data["results"][0]["id"]
    assert api(bob).put(f"/api/v1/notifications/{first}/read/").status_code == 404
    assert client.put(f"/api/v1/notifications/{first}/read/").status_code == 204
    assert client.get("/api/v1/notifications/unread-count/").data == {"unread": 2}
    assert client.put("/api/v1/notifications/read/").status_code == 204
    assert client.get("/api/v1/notifications/unread-count/").data == {"unread": 0}


def test_notifications_about_deleted_posts_disappear(api, alice, bob, make_post):
    post = make_post()
    api(bob).put(f"/api/v1/posts/{post.pk}/like/")
    api(alice).delete(f"/api/v1/posts/{post.pk}/")
    assert api(alice).get("/api/v1/notifications/").data["results"] == []


def test_digest_goes_to_verified_users_with_something_unread(api, make_user, make_post, bob):
    active = make_user("active", email_verified=True)
    unverified = make_user("unverified")
    make_user("quiet", email_verified=True)
    for author in (active, unverified):
        for _ in range(2):
            api(bob).put(f"/api/v1/posts/{make_post(author=author).pk}/like/")
    send_daily_digests()
    assert [(m.to, m.subject) for m in mail.outbox] == [
        (["active@example.com"], "You have 2 unread notifications")
    ]

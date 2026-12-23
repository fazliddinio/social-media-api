from datetime import timedelta

import pytest
from django.core.files.uploadedfile import SimpleUploadedFile
from django.utils import timezone
from PIL import Image

from apps.notifications.models import Notification
from apps.posts.models import Hashtag, Post, PostImage
from apps.posts.services import delete_post
from apps.posts.tasks import purge_deleted_posts

pytestmark = pytest.mark.django_db


def ids(response):
    return {row["id"] for row in response.data["results"]}


# Who can see what: (is the account private, post visibility) -> who can open it.
VISIBILITY = [
    (False, "public", {"visitor", "stranger", "follower", "author"}),
    (False, "followers", {"follower", "author"}),
    (False, "private", {"author"}),
    (True, "public", {"follower", "author"}),
    (True, "followers", {"follower", "author"}),
    (True, "private", {"author"}),
]


@pytest.mark.parametrize(("private_account", "visibility", "allowed"), VISIBILITY)
def test_every_endpoint_agrees_on_who_can_see_a_post(
    api, make_user, make_post, befriend, private_account, visibility, allowed
):
    author = make_user("author", is_private=private_account)
    follower, stranger, pending = make_user(), make_user(), make_user()
    befriend(follower, author)
    if private_account:
        api(pending).put("/api/v1/users/author/follow/")
    post = make_post("findme #topic", author=author, visibility=visibility)

    viewers = {"visitor": None, "stranger": stranger, "follower": follower, "author": author}
    if private_account:
        viewers["pending"] = pending
    for name, viewer in viewers.items():
        client, sees = api(viewer), name in allowed
        for url in (
            f"/api/v1/posts/{post.pk}/",
            f"/api/v1/posts/{post.pk}/comments/",
            f"/api/v1/posts/{post.pk}/likes/",
        ):
            assert client.get(url).status_code == (200 if sees else 404), (name, url)
        for url in (
            "/api/v1/posts/",
            "/api/v1/posts/?search=findme",
            "/api/v1/users/author/posts/",
            "/api/v1/hashtags/topic/posts/",
        ):
            assert (str(post.pk) in ids(client.get(url))) == sees, (name, url)


def test_write_a_post(api, alice):
    response = api(alice).post("/api/v1/posts/", {"content": "a < b & c #Django #django"})
    assert response.status_code == 201
    assert response.data["content"] == "a < b & c #Django #django"
    assert (response.data["kind"], response.data["visibility"]) == ("post", "public")
    assert list(Hashtag.objects.values_list("name", flat=True)) == ["django"]


@pytest.mark.parametrize("data", [{}, {"content": "   "}, {"content": "x" * 281}])
def test_empty_and_overlong_posts_are_rejected(api, alice, data):
    assert api(alice).post("/api/v1/posts/", data).status_code == 400
    assert not Post.objects.exists()


def test_visitors_cannot_write(api, make_post):
    post = make_post()
    assert api().post("/api/v1/posts/", {"content": "x"}).status_code == 401
    assert api().put(f"/api/v1/posts/{post.pk}/like/").status_code == 401
    assert api().post(f"/api/v1/posts/{post.pk}/comments/", {"content": "x"}).status_code == 401


def test_only_the_author_edits_and_deletes(api, alice, bob, make_post):
    post = make_post("old #before")
    url = f"/api/v1/posts/{post.pk}/"
    assert api(bob).patch(url, {"content": "hacked"}).status_code == 403
    assert api(bob).delete(url).status_code == 403

    response = api(alice).patch(url, {"content": "new #after"})
    assert response.data["content"] == "new #after"
    assert response.data["edited_at"] is not None
    assert [tag.name for tag in post.hashtags.all()] == ["after"]
    assert api(alice).patch(url, {"content": ""}).status_code == 400

    assert api(alice).delete(url).status_code == 204
    assert api(alice).get(url).status_code == 404


def test_images_are_cleaned_and_measured(api, alice, make_image):
    images = [make_image(f"{n}.png", "PNG", size=(30, 10)) for n in range(2)]
    response = api(alice).post("/api/v1/posts/", {"images": images}, format="multipart")
    assert response.status_code == 201
    assert [(i["width"], i["height"]) for i in response.data["images"]] == [(30, 10)] * 2
    assert Image.open(PostImage.objects.first().file).format == "PNG"


def test_bad_uploads_are_rejected(api, alice, make_image):
    html = SimpleUploadedFile("x.jpg", b"<script>alert(1)</script>", "image/jpeg")
    gif = make_image("x.gif", "GIF")
    too_many = [make_image() for _ in range(5)]
    for images in ([html], [gif], too_many):
        response = api(alice).post("/api/v1/posts/", {"images": images}, format="multipart")
        assert response.status_code == 400
    assert not Post.objects.exists()


def test_repost_once_and_undo(api, alice, bob, make_post):
    post = make_post()
    url = f"/api/v1/posts/{post.pk}/repost/"
    first, second = api(bob).put(url), api(bob).put(url)
    assert first.data["id"] == second.data["id"]
    assert (first.data["kind"], first.data["repost_of"]["id"]) == ("repost", str(post.pk))
    post.refresh_from_db()
    assert post.repost_count == 1

    again = api(alice).put(f"/api/v1/posts/{first.data['id']}/repost/")
    assert again.data["repost_of"]["id"] == str(post.pk)  # points at the original, not the repost

    for _ in range(2):
        assert api(bob).delete(url).status_code == 204
    post.refresh_from_db()
    assert post.repost_count == 1  # alice's is still there
    assert api(bob).put(url).status_code == 200


def test_a_quote_needs_words_and_a_public_original(api, bob, make_post, make_user):
    public, limited = make_post(), make_post(visibility="followers")
    client = api(bob)
    quote = client.post("/api/v1/posts/", {"content": "so true", "repost_of": str(public.pk)})
    assert quote.status_code == 201
    assert (quote.data["kind"], quote.data["repost_of"]["id"]) == ("quote", str(public.pk))
    assert client.post("/api/v1/posts/", {"repost_of": str(public.pk)}).status_code == 400
    hidden = {"content": "look", "repost_of": str(limited.pk)}
    assert client.post("/api/v1/posts/", hidden).status_code == 400


def test_followers_cannot_share_a_followers_only_post(api, alice, bob, make_post, befriend):
    befriend(bob, alice)
    post = make_post(visibility="followers")
    assert api(bob).get(f"/api/v1/posts/{post.pk}/").status_code == 200
    assert api(bob).put(f"/api/v1/posts/{post.pk}/repost/").status_code == 400


def test_shares_stop_showing_an_original_that_became_private(api, alice, bob, make_post):
    post = make_post("secret soon")
    repost = api(bob).put(f"/api/v1/posts/{post.pk}/repost/").data["id"]
    quote = (
        api(bob)
        .post("/api/v1/posts/", {"content": "my words", "repost_of": str(post.pk)})
        .data["id"]
    )
    api(alice).patch("/api/v1/users/me/", {"is_private": True})

    listed = api().get("/api/v1/users/bob/posts/").data["results"]
    assert [row["id"] for row in listed] == [quote]
    assert listed[0]["repost_of"] is None
    assert api().get(f"/api/v1/posts/{repost}/").status_code == 404


def test_deleting_a_post_removes_reposts_but_keeps_quotes(api, alice, bob, make_post):
    post = make_post()
    api(bob).put(f"/api/v1/posts/{post.pk}/repost/")
    api(bob).post("/api/v1/posts/", {"content": "mine", "repost_of": str(post.pk)})
    api(alice).delete(f"/api/v1/posts/{post.pk}/")
    left = api().get("/api/v1/posts/").data["results"]
    assert [(row["kind"], row["repost_of"]) for row in left] == [("quote", None)]


def test_likes_can_be_repeated_safely(api, bob, make_post):
    post = make_post()
    url = f"/api/v1/posts/{post.pk}/like/"
    for _ in range(2):
        assert api(bob).put(url).status_code == 204
    shown = api(bob).get(f"/api/v1/posts/{post.pk}/").data
    assert (shown["like_count"], shown["liked"]) == (1, True)
    assert api().get(f"/api/v1/posts/{post.pk}/").data["liked"] is False
    assert ids(api(bob).get("/api/v1/users/me/likes/")) == {str(post.pk)}

    for _ in range(2):
        assert api(bob).delete(url).status_code == 204
    shown = api(bob).get(f"/api/v1/posts/{post.pk}/").data
    assert (shown["like_count"], shown["liked"]) == (0, False)


def test_mentions_notify_only_people_who_can_see_the_post(
    alice, bob, make_user, make_post, befriend
):
    make_user("carol")
    befriend(bob, alice)
    make_post("hi @Bob and @carol, mail me at x@bob", visibility="followers")
    mentions = Notification.objects.filter(kind="mention")
    assert [n.recipient.username for n in mentions] == ["bob"]


def test_stats_are_for_the_author_only(api, alice, bob, make_post):
    post = make_post()
    api(bob).put(f"/api/v1/posts/{post.pk}/like/")
    assert api(bob).get(f"/api/v1/posts/{post.pk}/stats/").status_code == 403
    stats = api(alice).get(f"/api/v1/posts/{post.pk}/stats/").data
    assert stats["like_count"] == 1
    today = timezone.now().date().isoformat()
    assert [dict(day) for day in stats["likes_by_day"]] == [{"date": today, "likes": 1}]

    mine = api(alice).get("/api/v1/users/me/stats/").data
    assert (mine["posts"], mine["likes_received"], mine["top_post"]) == (1, 1, str(post.pk))
    assert api(bob).get("/api/v1/users/me/stats/").data["top_post"] is None


def test_old_deleted_posts_are_purged_with_their_files(alice, make_post, make_image):
    old, recent, live = (make_post(images=[make_image()]) for _ in range(3))
    delete_post(old)
    delete_post(recent)
    Post.objects.filter(pk=old.pk).update(deleted_at=timezone.now() - timedelta(days=31))
    files = {post.pk: post.images.get().file for post in (old, recent, live)}

    purge_deleted_posts()
    assert set(Post.objects.values_list("pk", flat=True)) == {recent.pk, live.pk}
    exists = {pk: file.storage.exists(file.name) for pk, file in files.items()}
    assert exists == {old.pk: False, recent.pk: True, live.pk: True}


def test_posting_is_rate_limited(api, alice):
    client = api(alice)
    codes = [client.post("/api/v1/posts/", {"content": "spam"}).status_code for _ in range(61)]
    assert codes == [201] * 60 + [429]
    assert client.get("/api/v1/posts/").status_code == 200

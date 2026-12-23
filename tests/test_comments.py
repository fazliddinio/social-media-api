import pytest

pytestmark = pytest.mark.django_db


@pytest.fixture
def comment_on(api):
    def comment_on(user, post, content="hi"):
        return api(user).post(f"/api/v1/posts/{post.pk}/comments/", {"content": content})

    return comment_on


def comment_count(post):
    post.refresh_from_db()
    return post.comment_count


def test_threads_are_one_level_deep(api, alice, bob, make_post, comment_on):
    post = make_post()
    top = comment_on(bob, post).data
    assert (top["parent"], str(top["post"])) == (None, str(post.pk))
    reply = api(alice).post(f"/api/v1/comments/{top['id']}/replies/", {"content": "hey"}).data
    nested = api(bob).post(f"/api/v1/comments/{reply['id']}/replies/", {"content": "yo"}).data
    assert str(reply["parent"]) == str(nested["parent"]) == top["id"]
    assert comment_count(post) == 3

    listed = api().get(f"/api/v1/posts/{post.pk}/comments/").data["results"]
    assert [(row["id"], row["reply_count"]) for row in listed] == [(top["id"], 2)]
    replies = api().get(f"/api/v1/comments/{top['id']}/replies/").data["results"]
    assert [row["content"] for row in replies] == ["hey", "yo"]


def test_only_the_author_edits(api, alice, bob, make_post, comment_on):
    comment = comment_on(bob, make_post()).data["id"]
    url = f"/api/v1/comments/{comment}/"
    assert api(alice).patch(url, {"content": "changed"}).status_code == 403
    response = api(bob).patch(url, {"content": "changed"})
    assert response.data["content"] == "changed"
    assert response.data["edited_at"] is not None
    assert api().get(url).data["content"] == "changed"


def test_author_and_post_owner_can_delete(api, alice, bob, make_user, make_post, comment_on):
    post, stranger = make_post(author=alice), make_user()
    first, second = (comment_on(bob, post).data["id"] for _ in range(2))
    assert api(stranger).delete(f"/api/v1/comments/{first}/").status_code == 403
    assert api(bob).delete(f"/api/v1/comments/{first}/").status_code == 204
    assert api(alice).delete(f"/api/v1/comments/{second}/").status_code == 204
    assert comment_count(post) == 0


def test_deleting_a_comment_takes_its_replies(api, alice, bob, make_post, comment_on):
    post = make_post()
    top, other = comment_on(bob, post).data["id"], comment_on(bob, post).data["id"]
    reply = api(alice).post(f"/api/v1/comments/{top}/replies/", {"content": "x"}).data["id"]
    api(bob).delete(f"/api/v1/comments/{top}/")
    assert comment_count(post) == 1
    for gone in (top, reply):
        assert api().get(f"/api/v1/comments/{gone}/").status_code == 404
    assert api(bob).post(f"/api/v1/comments/{top}/replies/", {"content": "x"}).status_code == 404
    assert api().get(f"/api/v1/comments/{other}/").status_code == 200


def test_comments_follow_the_visibility_of_their_post(
    api, alice, bob, make_post, comment_on, befriend
):
    befriend(bob, alice)
    comment = comment_on(bob, make_post(visibility="followers")).data["id"]
    url = f"/api/v1/comments/{comment}/"
    assert api(bob).get(url).status_code == 200
    assert api().get(url).status_code == 404
    api(bob).delete("/api/v1/users/alice/follow/")
    assert api(bob).get(url).status_code == 404


def test_like_a_comment(api, alice, bob, make_post, comment_on):
    comment = comment_on(bob, make_post()).data["id"]
    for _ in range(2):
        assert api(alice).put(f"/api/v1/comments/{comment}/like/").status_code == 204
    shown = api(alice).get(f"/api/v1/comments/{comment}/").data
    assert (shown["like_count"], shown["liked"]) == (1, True)
    api(alice).delete(f"/api/v1/comments/{comment}/like/")
    assert api(alice).get(f"/api/v1/comments/{comment}/").data["like_count"] == 0

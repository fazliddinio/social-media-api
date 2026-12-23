import pytest

from apps.notifications.models import Notification
from apps.relationships.models import Follow

pytestmark = pytest.mark.django_db


def counts(user):
    user.refresh_from_db()
    return user.followers_count, user.following_count


def usernames(response):
    return [row["user"]["username"] for row in response.data["results"]]


def test_follow_and_unfollow_can_be_repeated_safely(api, alice, bob):
    client = api(bob)
    for _ in range(2):
        response = client.put("/api/v1/users/alice/follow/")
        assert (response.status_code, response.data) == (200, {"status": "accepted"})
    assert (counts(alice), counts(bob)) == ((1, 0), (0, 1))

    for _ in range(2):
        assert client.delete("/api/v1/users/alice/follow/").status_code == 204
    assert (counts(alice), counts(bob)) == ((0, 0), (0, 0))


def test_a_private_account_approves_its_followers(api, make_user, bob):
    carol = make_user("carol", is_private=True)
    assert api(bob).put("/api/v1/users/carol/follow/").data == {"status": "pending"}
    assert counts(carol) == (0, 0)

    requests = api(carol).get("/api/v1/users/me/follow-requests/")
    assert usernames(requests) == ["bob"]
    url = f"/api/v1/users/me/follow-requests/{requests.data['results'][0]['id']}/"
    assert api(bob).put(url).status_code == 404  # you cannot approve yourself
    assert api(carol).put(url).status_code == 204
    assert (counts(carol), counts(bob)) == ((1, 0), (0, 1))
    assert api(carol).put(url).status_code == 404
    assert api(bob).get("/api/v1/users/carol/").data["follow_status"] == "accepted"


def test_a_declined_request_leaves_nothing_behind(api, make_user, bob):
    carol = make_user("carol", is_private=True)
    api(bob).put("/api/v1/users/carol/follow/")
    request = Follow.objects.get()
    url = f"/api/v1/users/me/follow-requests/{request.pk}/"
    assert api(carol).delete(url).status_code == 204
    assert not Follow.objects.exists()
    assert counts(carol) == (0, 0)


def test_you_cannot_follow_or_block_yourself(api, alice):
    assert api(alice).put("/api/v1/users/alice/follow/").status_code == 400
    assert api(alice).put("/api/v1/users/alice/block/").status_code == 400


def test_follower_lists_of_private_accounts_are_private(api, make_user, bob, befriend):
    carol = make_user("carol", is_private=True)
    befriend(bob, carol)
    for name in ("followers", "following"):
        url = f"/api/v1/users/carol/{name}/"
        assert api().get(url).status_code == 403
        assert api(make_user()).get(url).status_code == 403
        assert api(bob).get(url).status_code == 200
        assert api(carol).get(url).status_code == 200


def test_blocking_ends_follows_and_hides_both_people(api, alice, bob, make_post, befriend):
    befriend(alice, bob)
    befriend(bob, alice)
    alices, bobs = make_post(author=alice), make_post(author=bob)
    for _ in range(2):
        assert api(alice).put("/api/v1/users/bob/block/").status_code == 204

    assert (counts(alice), counts(bob)) == ((0, 0), (0, 0))
    for viewer, hidden, post in [(alice, "bob", bobs), (bob, "alice", alices)]:
        client = api(viewer)
        assert client.get(f"/api/v1/users/{hidden}/").status_code == 404
        assert client.put(f"/api/v1/users/{hidden}/follow/").status_code == 404
        assert client.get(f"/api/v1/posts/{post.pk}/").status_code == 404
        assert client.put(f"/api/v1/posts/{post.pk}/like/").status_code == 404
        assert (
            client.post(f"/api/v1/posts/{post.pk}/comments/", {"content": "x"}).status_code == 404
        )
        assert client.get("/api/v1/posts/").data["results"][0]["author"]["username"] != hidden

    assert usernames(api(alice).get("/api/v1/users/me/blocks/")) == ["bob"]
    assert api(alice).delete("/api/v1/users/bob/block/").status_code == 204
    assert api(alice).get("/api/v1/users/bob/").status_code == 200


def test_blocked_people_disappear_from_lists_and_notifications(
    api, alice, bob, make_user, make_post
):
    carol, post = make_user("carol"), make_post()
    for user in (bob, carol):
        api(user).put(f"/api/v1/posts/{post.pk}/like/")
        api(user).put("/api/v1/users/alice/follow/")
        api(user).post(f"/api/v1/posts/{post.pk}/comments/", {"content": "hi"})
    api(alice).put("/api/v1/users/bob/block/")

    client = api(alice)
    assert usernames(client.get(f"/api/v1/posts/{post.pk}/likes/")) == ["carol"]
    assert usernames(client.get("/api/v1/users/alice/followers/")) == ["carol"]
    comments = client.get(f"/api/v1/posts/{post.pk}/comments/").data["results"]
    assert [comment["author"]["username"] for comment in comments] == ["carol"]
    notifications = client.get("/api/v1/notifications/").data["results"]
    assert {row["actor"]["username"] for row in notifications} == {"carol"}
    assert client.get("/api/v1/notifications/unread-count/").data == {"unread": 3}


def test_suggestions_rank_by_people_in_common(api, alice, make_user, befriend):
    friends = [make_user() for _ in range(3)]
    popular, known, already = make_user("popular"), make_user("known"), make_user("already")
    for friend in friends:
        befriend(alice, friend)
        befriend(friend, popular)
        befriend(friend, already)
    befriend(friends[0], known)
    befriend(alice, already)

    suggestions = api(alice).get("/api/v1/users/me/suggestions/").data
    found = [(user["username"], user["mutual_count"]) for user in suggestions]
    assert found == [("popular", 3), ("known", 1)]


def test_following_notifies_once(api, alice, bob):
    for _ in range(2):
        api(bob).put("/api/v1/users/alice/follow/")
        api(bob).delete("/api/v1/users/alice/follow/")
    assert [n.kind for n in Notification.objects.filter(recipient=alice)] == ["follow"]

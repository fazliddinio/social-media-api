"""Real threads against a real database. SQLite allows one writer, so these need Postgres."""

from concurrent.futures import ThreadPoolExecutor
from threading import Barrier

import pytest
from django.db import connection, connections

from apps.likes.models import Like
from apps.likes.services import like, unlike
from apps.posts.models import Post
from apps.posts.services import repost
from apps.relationships.services import follow, unfollow

pytestmark = [
    pytest.mark.django_db(transaction=True),
    pytest.mark.skipif(connection.vendor != "postgresql", reason="needs Postgres"),
]


def at_the_same_time(*calls):
    barrier = Barrier(len(calls))

    def run(call):
        try:
            barrier.wait(timeout=10)
            return call()
        finally:
            connections.close_all()

    with ThreadPoolExecutor(len(calls)) as pool:
        return [future.result(timeout=20) for future in [pool.submit(run, c) for c in calls]]


def test_no_like_is_lost_when_many_people_like_at_once(make_user, make_post):
    post, users = make_post(), [make_user() for _ in range(8)]
    at_the_same_time(*(lambda user=user: like(user, post) for user in users))
    post.refresh_from_db()
    assert post.like_count == Like.objects.count() == 8


def test_double_tapping_counts_once(bob, make_post):
    post = make_post()
    at_the_same_time(*[lambda: like(bob, post)] * 6)
    post.refresh_from_db()
    assert post.like_count == Like.objects.count() == 1
    at_the_same_time(*[lambda: unlike(bob, post)] * 6)
    post.refresh_from_db()
    assert post.like_count == Like.objects.count() == 0


def test_double_tapping_repost_shares_once(bob, make_post):
    post = make_post()
    at_the_same_time(*[lambda: repost(bob, post)] * 6)
    post.refresh_from_db()
    assert post.repost_count == Post.objects.filter(repost_of=post).count() == 1


def test_following_each_other_at_once_does_not_deadlock(alice, bob):
    for _ in range(5):
        at_the_same_time(lambda: follow(alice, bob), lambda: follow(bob, alice))
        for user in (alice, bob):
            user.refresh_from_db()
            assert (user.followers_count, user.following_count) == (1, 1)
        at_the_same_time(
            lambda: unfollow(alice, bob),
            lambda: unfollow(alice, bob),
            lambda: unfollow(bob, alice),
        )
        for user in (alice, bob):
            user.refresh_from_db()
            assert (user.followers_count, user.following_count) == (0, 0)

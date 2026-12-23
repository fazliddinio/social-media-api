from datetime import timedelta

import pytest
from django.core.cache import cache
from django.utils import timezone

from apps.posts.models import Post

pytestmark = pytest.mark.django_db


def contents(response):
    return [row["content"] for row in response.data["results"]]


def test_home_feed_has_you_and_people_you_follow(api, alice, bob, make_user, make_post, befriend):
    befriend(bob, alice)
    make_post("from alice", author=alice)
    make_post("alice only", author=alice, visibility="private")
    make_post("from a stranger", author=make_user())
    make_post("from bob", author=bob)
    assert contents(api(bob).get("/api/v1/feed/")) == ["from bob", "from alice"]
    assert api().get("/api/v1/feed/").status_code == 401


def test_new_posts_do_not_shift_the_next_page(api, alice, make_post):
    for number in range(5):
        make_post(str(number))
    first = api(alice).get("/api/v1/feed/?page_size=2")
    make_post("arrived in between")
    second = api(alice).get(first.data["next"])
    assert contents(first) + contents(second) == ["4", "3", "2", "1"]


def test_explore_ranks_by_engagement(api, alice, make_post):
    quiet, loud, old = make_post("quiet"), make_post("loud"), make_post("old")
    make_post("limited", visibility="followers")
    Post.objects.filter(pk=quiet.pk).update(like_count=4)
    Post.objects.filter(pk=loud.pk).update(repost_count=2)
    week_ago = timezone.now() - timedelta(days=8)
    Post.objects.filter(pk=old.pk).update(like_count=99, created_at=week_ago)
    api(alice).put(f"/api/v1/posts/{quiet.pk}/repost/")
    assert contents(api(alice).get("/api/v1/feed/explore/")) == ["quiet", "loud"]


def test_hashtags_match_whole_words(api, make_post):
    make_post("#python rocks")
    make_post("#python3 rocks")
    assert contents(api().get("/api/v1/hashtags/Python/posts/")) == ["#python rocks"]


def test_trending_counts_recent_public_posts_only(api, make_post):
    make_post("#django #python")
    make_post("#django again #django")
    make_post("#secret #secret", visibility="private")
    old = make_post("#ancient")
    Post.objects.filter(pk=old.pk).update(created_at=timezone.now() - timedelta(days=2))
    cache.clear()
    assert api().get("/api/v1/hashtags/trending/").data == [
        {"name": "django", "post_count": 2},
        {"name": "python", "post_count": 1},
    ]

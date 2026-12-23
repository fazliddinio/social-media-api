"""
Management command to seed the database with realistic demo data.

Usage:
    python manage.py seed_data              # Default: 50 users, 500 posts
    python manage.py seed_data --users 100  # Custom user count
    python manage.py seed_data --flush      # Clear existing data first

Creates: users, posts (with reposts & replies), follows, likes,
comments (with nested replies), and notifications.
"""

import random

from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone
from faker import Faker

User = get_user_model()
fake = Faker()


class Command(BaseCommand):
    help = "Seed the database with realistic demo data."

    def add_arguments(self, parser):
        parser.add_argument(
            "--users", type=int, default=50, help="Number of users to create."
        )
        parser.add_argument(
            "--posts", type=int, default=500, help="Number of posts to create."
        )
        parser.add_argument(
            "--flush", action="store_true", help="Delete all existing data first."
        )

    @transaction.atomic
    def handle(self, *args, **options):
        num_users = options["users"]
        num_posts = options["posts"]

        if options["flush"]:
            self.stdout.write("Flushing existing data...")
            self._flush()

        self.stdout.write(f"Seeding {num_users} users, {num_posts} posts...")

        users = self._create_users(num_users)
        posts = self._create_posts(users, num_posts)
        self._create_follows(users)
        self._create_likes(users, posts)
        comments = self._create_comments(users, posts)
        self._create_notifications(users, posts, comments)

        self.stdout.write(self.style.SUCCESS(
            f"\nDone! Created:\n"
            f"  - {len(users)} users\n"
            f"  - {len(posts)} posts\n"
            f"  - Follows, likes, comments, and notifications"
        ))

    def _flush(self):
        """Remove all seeded data. Keeps the superuser."""
        from apps.comments.models import Comment
        from apps.follows.models import Follow
        from apps.likes.models import Like
        from apps.notifications.models import Notification
        from apps.posts.models import Post

        Notification.objects.all().delete()
        Like.objects.all().delete()
        Comment.objects.all().delete()
        Follow.objects.all().delete()
        Post.objects.all().delete()
        User.objects.filter(is_superuser=False).delete()

    def _create_users(self, count):
        """Create demo users with realistic profiles."""
        users = []
        hashtags = ["#tech", "#python", "#django", "#webdev", "#coding"]

        for i in range(count):
            user = User.objects.create_user(
                email=f"demo{i}@example.com",
                username=f"demo_user_{i}",
                password="demopass123",
                display_name=fake.name(),
                bio=f"{fake.text(max_nb_chars=120)} {random.choice(hashtags)}",
                is_email_verified=True,
                is_private=random.random() < 0.1,  # 10% private accounts
                is_verified=random.random() < 0.05,  # 5% verified
            )
            users.append(user)

            if (i + 1) % 10 == 0:
                self.stdout.write(f"  Created {i + 1}/{count} users")

        return users

    def _create_posts(self, users, count):
        """Create posts with hashtags, varying engagement levels."""
        from apps.posts.models import Post

        hashtag_pool = [
            "#python", "#django", "#javascript", "#react", "#devlife",
            "#opensource", "#webdev", "#coding", "#tech", "#ai",
            "#machinelearning", "#startup", "#design", "#ux", "#cloud",
        ]
        posts = []

        for i in range(count):
            author = random.choice(users)
            tags = " ".join(random.sample(hashtag_pool, k=random.randint(0, 3)))
            content = f"{fake.text(max_nb_chars=200)} {tags}".strip()

            post = Post.objects.create(
                author=author,
                content=content[:280],
                post_type="original",
                visibility=random.choice(["public"] * 8 + ["followers_only"] * 2),
                created_at=fake.date_time_between(
                    start_date="-30d", end_date="now", tzinfo=timezone.utc
                ),
            )
            posts.append(post)

            if (i + 1) % 100 == 0:
                self.stdout.write(f"  Created {i + 1}/{count} posts")

        # Create some replies (10% of total posts)
        reply_count = max(1, count // 10)
        for _ in range(reply_count):
            parent = random.choice(posts)
            author = random.choice(users)
            reply = Post.objects.create(
                author=author,
                content=fake.text(max_nb_chars=200),
                post_type="reply",
                parent_post=parent,
                visibility="public",
            )
            posts.append(reply)

        self.stdout.write(f"  Created {reply_count} replies")
        return posts

    def _create_follows(self, users):
        """Each user follows 5-20 random other users."""
        from apps.follows.models import Follow

        follows_created = 0
        for user in users:
            # Follow a random subset of other users
            num_follows = random.randint(5, min(20, len(users) - 1))
            targets = random.sample([u for u in users if u != user], k=num_follows)
            follows = [
                Follow(
                    follower=user,
                    following=target,
                    status="accepted",
                )
                for target in targets
            ]
            Follow.objects.bulk_create(follows, ignore_conflicts=True)
            follows_created += len(follows)

        self.stdout.write(f"  Created ~{follows_created} follow relationships")

    def _create_likes(self, users, posts):
        """Random users like random posts."""
        from apps.likes.models import Like

        post_ct = ContentType.objects.get_for_model(posts[0])
        likes_created = 0

        for post in random.sample(posts, k=min(len(posts), 300)):
            # Each post gets 0-15 likes
            likers = random.sample(users, k=random.randint(0, min(15, len(users))))
            likes = [
                Like(
                    user=liker,
                    content_type=post_ct,
                    object_id=post.id,
                )
                for liker in likers
            ]
            Like.objects.bulk_create(likes, ignore_conflicts=True)
            likes_created += len(likes)

            # Update denormalized counter
            post.like_count = len(likes)
            post.save(update_fields=["like_count"])

        self.stdout.write(f"  Created ~{likes_created} likes")

    def _create_comments(self, users, posts):
        """Create comments and nested replies on posts."""
        from apps.comments.models import Comment

        comments = []
        # Top-level comments on ~40% of posts
        for post in random.sample(posts, k=min(len(posts), 200)):
            num_comments = random.randint(1, 5)
            for _ in range(num_comments):
                comment = Comment.objects.create(
                    post=post,
                    author=random.choice(users),
                    content=fake.text(max_nb_chars=300),
                    depth=0,
                )
                comments.append(comment)

                # 30% chance of a reply to this comment
                if random.random() < 0.3:
                    reply = Comment.objects.create(
                        post=post,
                        author=random.choice(users),
                        content=fake.text(max_nb_chars=200),
                        parent_comment=comment,
                        depth=1,
                    )
                    comments.append(reply)

            # Update denormalized counter
            post.comment_count = num_comments
            post.save(update_fields=["comment_count"])

        self.stdout.write(f"  Created {len(comments)} comments")
        return comments

    def _create_notifications(self, users, posts, comments):
        """Create sample notifications."""
        from apps.notifications.models import Notification

        notifs = []
        post_ct = ContentType.objects.get_for_model(posts[0])

        for _ in range(min(200, len(posts))):
            post = random.choice(posts)
            sender = random.choice([u for u in users if u != post.author])
            notifs.append(
                Notification(
                    recipient=post.author,
                    sender=sender,
                    notification_type="like",
                    message=f"@{sender.username} liked your post",
                    content_type=post_ct,
                    object_id=post.id,
                    is_read=random.random() < 0.6,
                )
            )

        Notification.objects.bulk_create(notifs, ignore_conflicts=True)
        self.stdout.write(f"  Created {len(notifs)} notifications")

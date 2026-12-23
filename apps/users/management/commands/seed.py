import random
import secrets
from datetime import timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from apps.comments.services import add_comment
from apps.likes.services import like
from apps.posts.models import Post
from apps.posts.services import create_post, repost
from apps.relationships.services import follow

User = get_user_model()

NAMES = ["ada", "alan", "grace", "linus", "margaret", "dennis", "barbara", "ken", "radia", "edsger"]
POSTS = [
    "Shipped my first #django app today!",
    "Reading about database indexes. #postgres is full of surprises.",
    "Coffee first, then #python.",
    "Any tips for writing better tests? #testing",
    "Deleted 400 lines and nothing broke. Best day this week.",
    "Cursor pagination finally makes sense to me. #api",
    "Weekend plan: long walk, no screens.",
    "What is the smallest thing you automated that saved you the most time? #python",
]
COMMENTS = ["Nice!", "Same here.", "Tell us more?", "Congrats!", "I needed this today."]


class Command(BaseCommand):
    help = "Fill the database with a small demo network."

    def add_arguments(self, parser):
        parser.add_argument("--users", type=int, default=20)
        parser.add_argument("--posts", type=int, default=100)

    @transaction.atomic
    def handle(self, *args, users, posts, **options):
        # Random on every run, so a seeded server is never open to a password from the README.
        password = secrets.token_urlsafe(12)
        people = [self.create_person(number, password) for number in range(users)]
        for person in people:
            for other in random.sample(people, k=min(5, len(people))):
                if other != person:
                    follow(person, other)

        for _ in range(posts):
            post = create_post(random.choice(people), random.choice(POSTS))
            age = timedelta(minutes=random.randint(0, 3 * 24 * 60))
            Post.objects.filter(pk=post.pk).update(created_at=timezone.now() - age)
            for fan in random.sample(people, k=random.randint(0, len(people) // 2)):
                like(fan, post)
            for _ in range(random.randint(0, 2)):
                add_comment(random.choice(people), post, random.choice(COMMENTS))
            if random.random() < 0.2:
                repost(random.choice(people), post)

        self.stdout.write(self.style.SUCCESS(f"Created {users} users and {posts} posts."))
        self.stdout.write(f"Log in as {people[0].email} with the password {password}")

    def create_person(self, number, password):
        name = NAMES[number % len(NAMES)]
        username = f"{name}_{secrets.token_hex(3)}"
        return User.objects.create_user(
            f"{username}@example.com",
            username,
            password,
            display_name=name.title(),
            email_verified=True,
        )

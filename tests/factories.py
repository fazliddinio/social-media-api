"""
Factory Boy factories for all models.

WHY Factory Boy: Creates realistic test data with minimal boilerplate.
Factories handle FK relationships, unique constraints, and sequences
automatically, making tests cleaner and more maintainable than manual
Model.objects.create() calls.
"""

import factory
from django.contrib.auth import get_user_model
from django.contrib.contenttypes.models import ContentType

User = get_user_model()


class UserFactory(factory.django.DjangoModelFactory):
    """
    Creates a test user with a unique email and username.
    Password defaults to 'testpass123' — strong enough to pass Django validators.
    """

    class Meta:
        model = User
        skip_postgeneration_save = True

    email = factory.Sequence(lambda n: f"user{n}@example.com")
    username = factory.Sequence(lambda n: f"testuser{n}")
    display_name = factory.Faker("name")
    bio = factory.Faker("text", max_nb_chars=160)
    is_active = True
    is_email_verified = False

    @factory.lazy_attribute
    def password(self):
        return "testpass123"

    @classmethod
    def _create(cls, model_class, *args, **kwargs):
        """Override to use create_user() so the password gets hashed."""
        password = kwargs.pop("password", "testpass123")
        user = model_class.objects.create_user(password=password, **kwargs)
        return user


class PostFactory(factory.django.DjangoModelFactory):
    """Creates a test post. Defaults to an original, public post."""

    class Meta:
        model = "posts.Post"

    author = factory.SubFactory(UserFactory, is_email_verified=True)
    content = factory.Faker("text", max_nb_chars=280)
    post_type = "original"
    visibility = "public"


class CommentFactory(factory.django.DjangoModelFactory):
    """Creates a top-level comment on a post."""

    class Meta:
        model = "comments.Comment"

    author = factory.SubFactory(UserFactory, is_email_verified=True)
    post = factory.SubFactory(PostFactory)
    content = factory.Faker("text", max_nb_chars=500)
    depth = 0
    parent_comment = None


class FollowFactory(factory.django.DjangoModelFactory):
    """Creates an accepted follow relationship."""

    class Meta:
        model = "follows.Follow"

    follower = factory.SubFactory(UserFactory, is_email_verified=True)
    following = factory.SubFactory(UserFactory, is_email_verified=True)
    status = "accepted"


class LikeFactory(factory.django.DjangoModelFactory):
    """Creates a like on a post (default). Use with_comment trait for comments."""

    class Meta:
        model = "likes.Like"
        exclude = ["content_object"]

    user = factory.SubFactory(UserFactory, is_email_verified=True)
    content_object = factory.SubFactory(PostFactory)

    @factory.lazy_attribute
    def content_type(self):
        return ContentType.objects.get_for_model(self.content_object)

    @factory.lazy_attribute
    def object_id(self):
        return self.content_object.id


class MediaFactory(factory.django.DjangoModelFactory):
    """Creates a media attachment for a post."""

    class Meta:
        model = "posts.Media"

    post = factory.SubFactory(PostFactory)
    file = factory.django.FileField(filename="test_image.jpg")
    media_type = "image"
    width = 1920
    height = 1080
    alt_text = "Test image"


class NotificationFactory(factory.django.DjangoModelFactory):
    """Creates a notification."""

    class Meta:
        model = "notifications.Notification"

    recipient = factory.SubFactory(UserFactory, is_email_verified=True)
    sender = factory.SubFactory(UserFactory, is_email_verified=True)
    notification_type = "like_post"
    message = "liked your post"
    is_read = False

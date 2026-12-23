from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.core.validators import RegexValidator
from django.db import models
from django.db.models import Exists, OuterRef, Subquery, Value

from common.models import CreatedAtModel, UUIDModel

username_validator = RegexValidator(
    r"^[a-z0-9_]{3,30}\Z",
    "Use 3 to 30 characters: letters, numbers and underscores.",
)


class UserQuerySet(models.QuerySet):
    def visible_to(self, viewer):
        """Active accounts, minus any with a block between them and the viewer, either way."""
        users = self.filter(is_active=True)
        if viewer.is_anonymous:
            return users
        return users.exclude(blocks_made__blocked=viewer).exclude(blocks_received__blocker=viewer)

    def with_relationship_to(self, viewer):
        """Adds how the viewer and each user are connected, without one query per user."""
        if viewer.is_anonymous:
            return self.annotate(
                follow_status=Value(None, output_field=models.CharField(null=True)),
                follows_you=Value(False),
            )
        follows = self.model._meta.get_field("followers").related_model.objects
        return self.annotate(
            follow_status=Subquery(
                follows.filter(follower=viewer, followed=OuterRef("pk")).values("status")[:1]
            ),
            follows_you=Exists(
                follows.filter(follower=OuterRef("pk"), followed=viewer, status="accepted")
            ),
        )


class UserManager(BaseUserManager.from_queryset(UserQuerySet)):
    def create_user(self, email, username, password=None, **extra):
        user = self.model(email=email.lower(), username=username.lower(), **extra)
        user.set_password(password)
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, password=None, **extra):
        return self.create_user(
            email,
            username,
            password,
            is_staff=True,
            is_superuser=True,
            email_verified=True,
            **extra,
        )

    def get_by_natural_key(self, email):
        """Called on login. Emails are stored in lower case, so any capitalisation works."""
        return self.get(email=email.lower())


def avatar_path(user, filename):
    return f"avatars/{filename}"


class User(UUIDModel, CreatedAtModel, AbstractBaseUser, PermissionsMixin):
    email = models.EmailField(unique=True)
    username = models.CharField(max_length=30, unique=True, validators=[username_validator])
    display_name = models.CharField(max_length=50, blank=True)
    bio = models.CharField(max_length=160, blank=True)
    website = models.URLField(blank=True)
    avatar = models.ImageField(upload_to=avatar_path, blank=True)

    is_private = models.BooleanField(
        default=False, help_text="Posts are visible to approved followers only."
    )
    email_verified = models.BooleanField(default=False)
    is_active = models.BooleanField(default=True, help_text="Off means the account is deactivated.")
    is_staff = models.BooleanField(default=False)

    # Kept up to date by apps.relationships.services.
    followers_count = models.PositiveIntegerField(default=0, editable=False)
    following_count = models.PositiveIntegerField(default=0, editable=False)

    objects = UserManager()

    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    def __str__(self):
        return f"@{self.username}"

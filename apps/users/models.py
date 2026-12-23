"""
Custom User model and related models.

WHY a custom user model (AbstractBaseUser):
- Django's default User uses integer PKs and username-based auth.
- We need UUID PKs, email-based login, and social media-specific fields.
- MUST be defined BEFORE the first migration. Changing later is extremely painful.

WHY not AbstractUser:
- AbstractUser gives us fields we don't need (first_name, last_name).
- AbstractBaseUser gives full control over fields and authentication.
"""

from django.contrib.auth.models import AbstractBaseUser, BaseUserManager, PermissionsMixin
from django.db import models

from common.mixins import UUIDMixin, TimestampMixin


class CustomUserManager(BaseUserManager):
    """
    Custom manager for email-based authentication.

    WHY custom manager: AbstractBaseUser requires one. It defines how
    create_user() and create_superuser() work — Django's admin, management
    commands, and tests all rely on these methods.
    """

    def create_user(self, email, username, password=None, **extra_fields):
        if not email:
            raise ValueError("Email address is required")
        if not username:
            raise ValueError("Username is required")

        email = self.normalize_email(email)
        user = self.model(email=email, username=username, **extra_fields)
        user.set_password(password)  # Hashes the password — NEVER store plaintext
        user.save(using=self._db)
        return user

    def create_superuser(self, email, username, password=None, **extra_fields):
        extra_fields.setdefault("is_staff", True)
        extra_fields.setdefault("is_superuser", True)
        extra_fields.setdefault("is_email_verified", True)

        if not extra_fields.get("is_staff"):
            raise ValueError("Superuser must have is_staff=True.")
        if not extra_fields.get("is_superuser"):
            raise ValueError("Superuser must have is_superuser=True.")

        return self.create_user(email, username, password, **extra_fields)


class CustomUser(UUIDMixin, TimestampMixin, AbstractBaseUser, PermissionsMixin):
    """
    Custom user model for the social media platform.

    Authentication is email-based (not username). Username is used
    for public profile URLs (/users/{username}/).
    """

    # ── Core Authentication Fields ───────────────────
    email = models.EmailField(
        unique=True,
        db_index=True,
        help_text="Primary login credential. Must be unique.",
    )
    username = models.CharField(
        max_length=30,
        unique=True,
        db_index=True,
        help_text="Public handle. Used in profile URLs.",
    )

    # ── Profile Fields ───────────────────────────────
    display_name = models.CharField(
        max_length=50,
        blank=True,
        help_text="Display name shown on profile. Can differ from username.",
    )
    bio = models.TextField(
        max_length=160,
        blank=True,
        help_text="Short biography. Max 160 characters (like Twitter).",
    )
    avatar = models.ImageField(
        upload_to="avatars/%Y/%m/",
        blank=True,
        null=True,
        help_text="Profile picture. Uploaded to S3 in production.",
    )
    cover_image = models.ImageField(
        upload_to="covers/%Y/%m/",
        blank=True,
        null=True,
        help_text="Cover/banner image for profile page.",
    )
    website_url = models.URLField(
        max_length=200,
        blank=True,
        help_text="Personal website link shown on profile.",
    )
    date_of_birth = models.DateField(
        null=True,
        blank=True,
        help_text="Used for age verification. Never exposed publicly.",
    )

    # ── Account Status Fields ────────────────────────
    is_verified = models.BooleanField(
        default=False,
        help_text="Blue tick. Set by admins for notable accounts.",
    )
    is_email_verified = models.BooleanField(
        default=False,
        help_text="Email verification status. Required before posting.",
    )
    is_private = models.BooleanField(
        default=False,
        help_text="Private account. Followers must be approved.",
    )
    is_active = models.BooleanField(
        default=True,
        help_text="Soft delete flag. Deactivated accounts keep data.",
    )
    is_staff = models.BooleanField(default=False)

    # ── Metadata ─────────────────────────────────────
    last_active = models.DateTimeField(
        null=True,
        blank=True,
        help_text="Last API request timestamp. Updated periodically.",
    )

    # ── Denormalized Counters ────────────────────────
    # WHY denormalized: Counting followers/following via JOIN on every
    # profile view is expensive. These counters are updated atomically
    # via F() expressions when follows change.
    followers_count = models.PositiveIntegerField(default=0)
    following_count = models.PositiveIntegerField(default=0)
    posts_count = models.PositiveIntegerField(default=0)

    objects = CustomUserManager()

    # Tell Django to use email for authentication instead of username
    USERNAME_FIELD = "email"
    REQUIRED_FIELDS = ["username"]

    class Meta:
        verbose_name = "user"
        verbose_name_plural = "users"
        ordering = ["-created_at"]

    def __str__(self):
        return f"@{self.username}"

    @property
    def full_display_name(self):
        """Return display_name if set, otherwise username."""
        return self.display_name or self.username


class Block(UUIDMixin, TimestampMixin, models.Model):
    """
    User blocking system.

    WHY a separate model: Blocking affects many features (feed, search,
    notifications, likes, comments). A dedicated model makes it easy
    to check blocks across the codebase.
    """

    blocker = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="blocking",
        help_text="User who initiated the block.",
    )
    blocked = models.ForeignKey(
        CustomUser,
        on_delete=models.CASCADE,
        related_name="blocked_by",
        help_text="User who has been blocked.",
    )

    class Meta:
        constraints = [
            # Prevent duplicate blocks
            models.UniqueConstraint(
                fields=["blocker", "blocked"],
                name="unique_block",
            ),
            # Prevent users from blocking themselves
            models.CheckConstraint(
                check=~models.Q(blocker=models.F("blocked")),
                name="no_self_block",
            ),
        ]

    def __str__(self):
        return f"{self.blocker.username} blocked {self.blocked.username}"

"""
User serializers — different serializers for different contexts.

WHY multiple serializers:
- Registration needs write-only password fields + validation.
- Public profile hides sensitive fields (email, date_of_birth).
- Private profile (own account) shows everything.
- Update serializer handles file uploads separately.
This follows the principle of least privilege — never expose more data than needed.
"""

from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from rest_framework import serializers
from rest_framework_simplejwt.serializers import TokenObtainPairSerializer

User = get_user_model()


class UserRegistrationSerializer(serializers.ModelSerializer):
    """
    Handles user registration with proper validation.

    WHY write_only password fields: Passwords should NEVER appear
    in API responses. write_only=True ensures DRF excludes them
    from serialized output.
    """

    password = serializers.CharField(
        write_only=True,
        min_length=8,
        help_text="At least 8 characters. Validated against Django's password validators.",
    )
    password_confirm = serializers.CharField(
        write_only=True,
        help_text="Must match the password field.",
    )

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "display_name",
            "password", "password_confirm",
        ]
        read_only_fields = ["id"]

    def validate_email(self, value):
        """Normalize email to lowercase to prevent duplicate accounts."""
        return value.lower()

    def validate_username(self, value):
        """Ensure username contains only valid characters."""
        if not value.isalnum() and "_" not in value:
            raise serializers.ValidationError(
                "Username may only contain letters, numbers, and underscores."
            )
        if len(value) < 3:
            raise serializers.ValidationError(
                "Username must be at least 3 characters long."
            )
        return value.lower()

    def validate(self, attrs):
        """Cross-field validation: passwords must match."""
        if attrs["password"] != attrs["password_confirm"]:
            raise serializers.ValidationError(
                {"password_confirm": "Passwords do not match."}
            )
        # Run Django's built-in password validators (length, common passwords, etc.)
        validate_password(attrs["password"])
        return attrs

    def create(self, validated_data):
        validated_data.pop("password_confirm")
        return User.objects.create_user(**validated_data)


class UserPublicSerializer(serializers.ModelSerializer):
    """
    Read-only serializer for public-facing user profiles.

    WHY a separate public serializer: Other users should NOT see
    email, date_of_birth, or other private fields. This serializer
    only exposes what's appropriate for a public profile page.
    """

    is_following = serializers.SerializerMethodField()

    class Meta:
        model = User
        fields = [
            "id", "username", "display_name", "bio", "avatar",
            "cover_image", "is_verified", "is_private", "website_url",
            "followers_count", "following_count", "posts_count",
            "is_following", "created_at",
        ]
        read_only_fields = fields

    def get_is_following(self, obj):
        """Check if the requesting user follows this profile."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        if request.user == obj:
            return None  # Don't show follow status on own profile

        from apps.follows.models import Follow

        return Follow.objects.filter(
            follower=request.user,
            following=obj,
            status="accepted",
        ).exists()


class UserPrivateSerializer(serializers.ModelSerializer):
    """
    Full profile serializer for the account owner.
    Includes all fields including sensitive ones like email.
    """

    class Meta:
        model = User
        fields = [
            "id", "email", "username", "display_name", "bio",
            "avatar", "cover_image", "is_verified", "is_email_verified",
            "is_private", "website_url", "date_of_birth",
            "followers_count", "following_count", "posts_count",
            "last_active", "created_at", "updated_at",
        ]
        read_only_fields = [
            "id", "email", "is_verified", "is_email_verified",
            "followers_count", "following_count", "posts_count",
            "last_active", "created_at", "updated_at",
        ]


class UserUpdateSerializer(serializers.ModelSerializer):
    """
    Serializer for profile updates (PUT/PATCH).

    WHY separate from private serializer: Update operations
    need different field settings (some fields should be writable
    here but read-only in the private serializer, like avatar).
    """

    class Meta:
        model = User
        fields = [
            "display_name", "bio", "avatar", "cover_image",
            "is_private", "website_url", "date_of_birth",
        ]

    def validate_bio(self, value):
        from common.utils import sanitize_content
        return sanitize_content(value)


class UserAvatarSerializer(serializers.ModelSerializer):
    """
    Dedicated serializer for avatar upload.
    Accepts multipart/form-data with a single image file.
    """

    class Meta:
        model = User
        fields = ["avatar"]

    def validate_avatar(self, value):
        # Limit file size to 5MB
        if value.size > 5 * 1024 * 1024:
            raise serializers.ValidationError("Avatar image must be under 5MB.")
        # Validate file type
        valid_types = ["image/jpeg", "image/png", "image/webp"]
        if value.content_type not in valid_types:
            raise serializers.ValidationError(
                "Avatar must be JPEG, PNG, or WebP format."
            )
        return value


class ChangePasswordSerializer(serializers.Serializer):
    """
    Password change serializer.

    WHY require old_password: Prevents unauthorized password changes
    if someone gains access to an authenticated session. The old
    password acts as re-authentication.
    """

    old_password = serializers.CharField(required=True, write_only=True)
    new_password = serializers.CharField(required=True, write_only=True, min_length=8)
    new_password_confirm = serializers.CharField(required=True, write_only=True)

    def validate_old_password(self, value):
        user = self.context["request"].user
        if not user.check_password(value):
            raise serializers.ValidationError("Current password is incorrect.")
        return value

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "New passwords do not match."}
            )
        validate_password(attrs["new_password"])
        return attrs


class PasswordResetRequestSerializer(serializers.Serializer):
    """Request a password reset email."""
    email = serializers.EmailField()


class PasswordResetConfirmSerializer(serializers.Serializer):
    """Confirm password reset with token."""
    token = serializers.CharField()
    new_password = serializers.CharField(min_length=8, write_only=True)
    new_password_confirm = serializers.CharField(write_only=True)

    def validate(self, attrs):
        if attrs["new_password"] != attrs["new_password_confirm"]:
            raise serializers.ValidationError(
                {"new_password_confirm": "Passwords do not match."}
            )
        validate_password(attrs["new_password"])
        return attrs


class EmailVerifySerializer(serializers.Serializer):
    """Verify email with signed token."""
    token = serializers.CharField()


class CustomTokenObtainPairSerializer(TokenObtainPairSerializer):
    """
    Customizes the JWT payload to include useful user info.

    WHY custom claims: The default JWT only contains user_id and exp.
    Adding username and email means the frontend can display user info
    from the token without making an extra API call.
    """

    @classmethod
    def get_token(cls, user):
        token = super().get_token(user)

        # Add custom claims to the token payload
        token["username"] = user.username
        token["email"] = user.email
        token["is_verified"] = user.is_verified

        return token

    def validate(self, attrs):
        data = super().validate(attrs)

        # Add user info to the response body (not just the token)
        data["user"] = {
            "id": str(self.user.id),
            "username": self.user.username,
            "email": self.user.email,
            "display_name": self.user.full_display_name,
            "avatar": self.user.avatar.url if self.user.avatar else None,
            "is_verified": self.user.is_verified,
        }

        return data


class UserMinimalSerializer(serializers.ModelSerializer):
    """
    Minimal user serializer for embedding in other responses
    (e.g., post author, comment author, notification sender).
    """

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "avatar", "is_verified"]
        read_only_fields = fields

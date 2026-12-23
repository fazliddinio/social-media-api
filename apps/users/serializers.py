from django.contrib.auth import get_user_model
from django.contrib.auth.password_validation import validate_password
from django.core.exceptions import ValidationError as DjangoValidationError
from django.db import transaction
from rest_framework import serializers

from apps.relationships.models import Follow
from common.images import UploadedImageField

from .models import username_validator
from .tokens import user_from_email_token, user_from_reset_token

User = get_user_model()


class LowercaseEmailField(serializers.EmailField):
    def to_internal_value(self, data):
        return super().to_internal_value(data).lower()


class LowercaseCharField(serializers.CharField):
    def to_internal_value(self, data):
        return super().to_internal_value(data).lower()


def check_password_strength(password, user, field):
    try:
        validate_password(password, user=user)
    except DjangoValidationError as error:
        raise serializers.ValidationError({field: error.messages}) from error


class UserSummarySerializer(serializers.ModelSerializer):
    """The short form shown next to posts, comments and notifications."""

    class Meta:
        model = User
        fields = ["id", "username", "display_name", "avatar"]
        read_only_fields = fields


class ProfileSerializer(serializers.ModelSerializer):
    follow_status = serializers.ChoiceField(
        choices=Follow.Status.choices,
        read_only=True,
        allow_null=True,
        help_text="Your follow of this user. Null if you do not follow them.",
    )
    follows_you = serializers.BooleanField(read_only=True)

    class Meta:
        model = User
        fields = [
            "id",
            "username",
            "display_name",
            "bio",
            "website",
            "avatar",
            "is_private",
            "followers_count",
            "following_count",
            "follow_status",
            "follows_you",
            "created_at",
        ]
        read_only_fields = fields


class SuggestionSerializer(ProfileSerializer):
    mutual_count = serializers.IntegerField(
        read_only=True, help_text="How many people you follow also follow this user."
    )

    class Meta(ProfileSerializer.Meta):
        fields = [*ProfileSerializer.Meta.fields, "mutual_count"]
        read_only_fields = fields


class MeSerializer(serializers.ModelSerializer):
    avatar = UploadedImageField(required=False)

    class Meta:
        model = User
        fields = [
            "id",
            "email",
            "email_verified",
            "username",
            "display_name",
            "bio",
            "website",
            "avatar",
            "is_private",
            "followers_count",
            "following_count",
            "created_at",
        ]
        read_only_fields = [
            "id",
            "email",
            "email_verified",
            "username",
            "followers_count",
            "following_count",
            "created_at",
        ]

    def update(self, user, validated_data):
        old_avatar = user.avatar.name if "avatar" in validated_data else ""
        user = super().update(user, validated_data)
        if old_avatar:
            transaction.on_commit(lambda: user.avatar.storage.delete(old_avatar), robust=True)
        return user


class RegisterSerializer(serializers.ModelSerializer):
    email = LowercaseEmailField()
    username = LowercaseCharField(validators=[username_validator])
    password = serializers.CharField(write_only=True, style={"input_type": "password"})

    class Meta:
        model = User
        fields = ["id", "email", "username", "display_name", "password"]

    def validate_email(self, email):
        if User.objects.filter(email=email).exists():
            raise serializers.ValidationError("An account with this email already exists.")
        return email

    def validate_username(self, username):
        if User.objects.filter(username=username).exists():
            raise serializers.ValidationError("This username is taken.")
        return username

    def validate(self, attrs):
        profile = {key: value for key, value in attrs.items() if key != "password"}
        check_password_strength(attrs["password"], User(**profile), "password")
        return attrs

    def create(self, validated_data):
        return User.objects.create_user(**validated_data)


class ChangePasswordSerializer(serializers.Serializer):
    current_password = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate_current_password(self, password):
        if not self.context["request"].user.check_password(password):
            raise serializers.ValidationError("This is not your current password.")
        return password

    def validate(self, attrs):
        check_password_strength(attrs["new_password"], self.context["request"].user, "new_password")
        return attrs


class RequestPasswordResetSerializer(serializers.Serializer):
    email = LowercaseEmailField()


class ResetPasswordSerializer(serializers.Serializer):
    user = serializers.CharField(write_only=True)
    token = serializers.CharField(write_only=True)
    new_password = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = user_from_reset_token(attrs["user"], attrs["token"])
        if user is None:
            raise serializers.ValidationError({"token": "This link is invalid or has expired."})
        check_password_strength(attrs["new_password"], user, "new_password")
        return {"user": user, "new_password": attrs["new_password"]}


class VerifyEmailSerializer(serializers.Serializer):
    token = serializers.CharField(write_only=True)

    def validate(self, attrs):
        user = user_from_email_token(attrs["token"])
        if user is None:
            raise serializers.ValidationError({"token": "This link is invalid or has expired."})
        return {"user": user}

"""
Follow serializers.
"""

from django.contrib.auth import get_user_model
from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer
from .models import Follow

User = get_user_model()


class FollowSerializer(serializers.ModelSerializer):
    """Serializer for follow relationships."""

    follower = UserMinimalSerializer(read_only=True)
    following = UserMinimalSerializer(read_only=True)
    is_mutual = serializers.SerializerMethodField()

    class Meta:
        model = Follow
        fields = ["id", "follower", "following", "status", "is_mutual", "created_at"]
        read_only_fields = fields

    def get_is_mutual(self, obj):
        """Check if the follow relationship is mutual."""
        return Follow.objects.filter(
            follower=obj.following,
            following=obj.follower,
            status="accepted",
        ).exists()


class FollowerListSerializer(serializers.ModelSerializer):
    """Serializer for listing followers — focuses on the follower user."""

    user = serializers.SerializerMethodField()
    is_following_back = serializers.SerializerMethodField()

    class Meta:
        model = Follow
        fields = ["id", "user", "is_following_back", "created_at"]

    def get_user(self, obj):
        return UserMinimalSerializer(obj.follower, context=self.context).data

    def get_is_following_back(self, obj):
        """Check if the profile owner follows this person back."""
        return Follow.objects.filter(
            follower=obj.following,
            following=obj.follower,
            status="accepted",
        ).exists()


class FollowingListSerializer(serializers.ModelSerializer):
    """Serializer for listing who a user follows — focuses on the followed user."""

    user = serializers.SerializerMethodField()
    is_mutual = serializers.SerializerMethodField()

    class Meta:
        model = Follow
        fields = ["id", "user", "is_mutual", "created_at"]

    def get_user(self, obj):
        return UserMinimalSerializer(obj.following, context=self.context).data

    def get_is_mutual(self, obj):
        return Follow.objects.filter(
            follower=obj.following,
            following=obj.follower,
            status="accepted",
        ).exists()


class FollowRequestSerializer(serializers.ModelSerializer):
    """Serializer for pending follow requests."""

    follower = UserMinimalSerializer(read_only=True)

    class Meta:
        model = Follow
        fields = ["id", "follower", "created_at"]


class UserSuggestionSerializer(serializers.ModelSerializer):
    """Serializer for follow suggestions (people you might know)."""

    mutual_followers_count = serializers.IntegerField(read_only=True)
    is_following = serializers.BooleanField(read_only=True, default=False)

    class Meta:
        model = User
        fields = [
            "id", "username", "display_name", "avatar",
            "is_verified", "bio", "mutual_followers_count", "is_following",
        ]

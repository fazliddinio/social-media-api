"""
Like serializers.
"""

from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer
from .models import Like


class LikeSerializer(serializers.ModelSerializer):
    """Serializer for displaying who liked something."""

    user = UserMinimalSerializer(read_only=True)

    class Meta:
        model = Like
        fields = ["id", "user", "created_at"]
        read_only_fields = fields


class LikeToggleResponseSerializer(serializers.Serializer):
    """Response shape for the toggle like endpoint."""

    liked = serializers.BooleanField()
    like_count = serializers.IntegerField()

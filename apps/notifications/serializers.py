"""
Notification serializers.
"""

from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer
from .models import Notification


class NotificationSerializer(serializers.ModelSerializer):
    """Serializer for notification list."""

    sender = UserMinimalSerializer(read_only=True)

    class Meta:
        model = Notification
        fields = [
            "id", "sender", "notification_type", "message",
            "is_read", "object_id", "created_at",
        ]
        read_only_fields = fields

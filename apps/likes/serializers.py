from rest_framework import serializers

from apps.users.serializers import UserSummarySerializer

from .models import Like


class LikerSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(read_only=True)

    class Meta:
        model = Like
        fields = ["id", "user", "created_at"]
        read_only_fields = fields

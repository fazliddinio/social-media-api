from rest_framework import serializers

from apps.users.serializers import UserSummarySerializer

from .models import Block, Follow


class FollowerSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(source="follower", read_only=True)

    class Meta:
        model = Follow
        fields = ["id", "user", "created_at"]
        read_only_fields = fields


class FollowingSerializer(FollowerSerializer):
    user = UserSummarySerializer(source="followed", read_only=True)


class BlockSerializer(serializers.ModelSerializer):
    user = UserSummarySerializer(source="blocked", read_only=True)

    class Meta:
        model = Block
        fields = ["id", "user", "created_at"]
        read_only_fields = fields


class FollowStatusSerializer(serializers.ModelSerializer):
    class Meta:
        model = Follow
        fields = ["status"]
        read_only_fields = fields

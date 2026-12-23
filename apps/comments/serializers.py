from rest_framework import serializers

from apps.users.serializers import UserSummarySerializer

from .models import Comment


class CommentSerializer(serializers.ModelSerializer):
    author = UserSummarySerializer(read_only=True)
    reply_count = serializers.IntegerField(read_only=True)
    liked = serializers.BooleanField(read_only=True, help_text="Whether you like this comment.")

    class Meta:
        model = Comment
        fields = [
            "id",
            "post",
            "parent",
            "author",
            "content",
            "like_count",
            "reply_count",
            "liked",
            "created_at",
            "edited_at",
        ]
        read_only_fields = [field for field in fields if field != "content"]

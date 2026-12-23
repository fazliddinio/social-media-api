"""
Comment serializers with recursive nested replies.

WHY SerializerMethodField for replies (not nested serializer):
- Nested serializers would eagerly load ALL replies at all depths.
- SerializerMethodField lets us control the depth and limit the number
  of replies loaded, preventing slow responses on popular posts.
"""

from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer
from .models import Comment


class CommentCreateSerializer(serializers.ModelSerializer):
    """Serializer for creating top-level comments."""

    class Meta:
        model = Comment
        fields = ["id", "content"]
        read_only_fields = ["id"]

    def validate_content(self, value):
        from common.utils import sanitize_content
        cleaned = sanitize_content(value)
        if len(cleaned) > 500:
            raise serializers.ValidationError(
                "Comment must be 500 characters or fewer."
            )
        return cleaned

    def create(self, validated_data):
        validated_data["author"] = self.context["request"].user
        validated_data["post_id"] = self.context["post_id"]
        validated_data["depth"] = 0
        return super().create(validated_data)


class CommentReplySerializer(serializers.ModelSerializer):
    """Serializer for creating replies to comments."""

    class Meta:
        model = Comment
        fields = ["id", "content"]
        read_only_fields = ["id"]

    def validate_content(self, value):
        from common.utils import sanitize_content
        cleaned = sanitize_content(value)
        if len(cleaned) > 500:
            raise serializers.ValidationError(
                "Reply must be 500 characters or fewer."
            )
        return cleaned

    def validate(self, attrs):
        parent = self.context.get("parent_comment")
        if parent and parent.depth >= Comment.MAX_DEPTH:
            raise serializers.ValidationError(
                f"Maximum reply depth ({Comment.MAX_DEPTH}) reached."
            )
        return attrs

    def create(self, validated_data):
        parent = self.context["parent_comment"]
        validated_data["author"] = self.context["request"].user
        validated_data["post"] = parent.post
        validated_data["parent_comment"] = parent
        validated_data["depth"] = parent.depth + 1
        return super().create(validated_data)


class CommentSerializer(serializers.ModelSerializer):
    """
    Comment serializer with recursive replies.

    Uses SerializerMethodField to include nested replies while
    respecting the max depth limit. This prevents infinite recursion
    and controls the amount of data returned.
    """

    author = UserMinimalSerializer(read_only=True)
    replies = serializers.SerializerMethodField()
    reply_count = serializers.SerializerMethodField()
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Comment
        fields = [
            "id", "author", "content", "depth", "like_count",
            "reply_count", "replies", "is_liked", "is_deleted",
            "created_at", "updated_at",
        ]
        read_only_fields = fields

    def get_replies(self, obj):
        """
        Recursively serialize replies, limited to MAX_DEPTH.

        WHY depth check: Without it, a deeply nested comment tree
        would cause infinite recursion and a stack overflow.
        """
        if obj.depth >= Comment.MAX_DEPTH:
            return []

        replies = (
            obj.replies.filter(is_deleted=False)
            .select_related("author")[:5]  # Limit inline replies to 5
        )
        return CommentSerializer(
            replies, many=True, context=self.context
        ).data

    def get_reply_count(self, obj):
        """Total number of replies (even if not all are serialized)."""
        return obj.replies.filter(is_deleted=False).count()

    def get_is_liked(self, obj):
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        from apps.likes.models import Like
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(Comment)
        return Like.objects.filter(
            user=request.user, content_type=ct, object_id=obj.id
        ).exists()

    def to_representation(self, instance):
        """Show placeholder text for deleted comments instead of hiding them."""
        data = super().to_representation(instance)
        if instance.is_deleted:
            data["content"] = "[Comment deleted]"
            data["author"] = None
        return data

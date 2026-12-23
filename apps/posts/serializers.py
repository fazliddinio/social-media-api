"""
Post serializers — different serializers for list vs detail views.

WHY lightweight list serializer: Feed endpoints may return 20+ posts.
Including full author profiles, all media metadata, and reply threads
for each post wastes bandwidth. The list serializer returns just enough
to render a feed card; detail serializer returns everything.
"""

from rest_framework import serializers

from apps.users.serializers import UserMinimalSerializer
from .models import Media, Post


class MediaSerializer(serializers.ModelSerializer):
    """Serializer for media attachments."""

    class Meta:
        model = Media
        fields = [
            "id", "file", "media_type", "width", "height",
            "duration", "thumbnail_url", "alt_text",
        ]
        read_only_fields = ["id", "width", "height", "duration", "thumbnail_url"]


class MediaUploadSerializer(serializers.ModelSerializer):
    """Serializer for uploading media files."""

    class Meta:
        model = Media
        fields = ["file", "media_type", "alt_text"]

    def validate_file(self, value):
        # Limit file size to 10MB
        if value.size > 10 * 1024 * 1024:
            raise serializers.ValidationError("File size must be under 10MB.")
        return value


class PostCreateSerializer(serializers.ModelSerializer):
    """
    Serializer for creating posts.

    Handles content validation, post type, and media upload.
    The author is automatically set from the request context.
    """

    media_files = serializers.ListField(
        child=serializers.FileField(),
        required=False,
        write_only=True,
        max_length=4,
        help_text="Up to 4 media files per post.",
    )

    class Meta:
        model = Post
        fields = [
            "id", "content", "post_type", "parent_post",
            "visibility", "media_files",
        ]
        read_only_fields = ["id"]

    def validate_content(self, value):
        """Sanitize HTML and validate length."""
        from common.utils import sanitize_content
        cleaned = sanitize_content(value)
        if len(cleaned) > 280:
            raise serializers.ValidationError(
                "Post content must be 280 characters or fewer."
            )
        return cleaned

    def validate(self, attrs):
        """
        Cross-field validation for post types.

        - Reposts don't need content (but quote reposts do)
        - Replies must have a parent_post
        - Original posts can't have a parent_post
        """
        post_type = attrs.get("post_type", "original")
        parent = attrs.get("parent_post")
        content = attrs.get("content", "")

        if post_type == "reply" and not parent:
            raise serializers.ValidationError(
                {"parent_post": "Replies must reference a parent post."}
            )

        if post_type == "repost" and not parent:
            raise serializers.ValidationError(
                {"parent_post": "Reposts must reference the original post."}
            )

        if post_type == "quote_repost" and not content:
            raise serializers.ValidationError(
                {"content": "Quote reposts must include a comment."}
            )

        if post_type == "original" and not content and not attrs.get("media_files"):
            raise serializers.ValidationError(
                "Posts must have either text content or media."
            )

        return attrs

    def create(self, validated_data):
        media_files = validated_data.pop("media_files", [])
        # Author is set from the view context, not from user input
        validated_data["author"] = self.context["request"].user
        post = Post.objects.create(**validated_data)

        # Create media objects for uploaded files
        for file in media_files:
            content_type = getattr(file, "content_type", "")
            if "video" in content_type:
                media_type = "video"
            elif "gif" in content_type:
                media_type = "gif"
            else:
                media_type = "image"

            Media.objects.create(
                post=post,
                file=file,
                media_type=media_type,
            )

        return post


class PostListSerializer(serializers.ModelSerializer):
    """
    Lightweight serializer for post lists (feeds, timelines).

    WHY minimal: In a feed of 20+ posts, including full author
    profiles, complete media metadata, and nested replies for
    each post would be wasteful. This serializer includes just
    enough data to render a feed card.
    """

    author = UserMinimalSerializer(read_only=True)
    media = MediaSerializer(many=True, read_only=True)
    is_liked = serializers.SerializerMethodField()

    class Meta:
        model = Post
        fields = [
            "id", "author", "content", "post_type", "parent_post",
            "visibility", "media", "like_count", "comment_count",
            "repost_count", "is_liked", "created_at",
        ]
        read_only_fields = fields

    def get_is_liked(self, obj):
        """Check if the requesting user has liked this post."""
        request = self.context.get("request")
        if not request or not request.user.is_authenticated:
            return False
        # Use prefetched data if available to avoid N+1 queries
        if hasattr(obj, "_is_liked"):
            return obj._is_liked
        from apps.likes.models import Like
        from django.contrib.contenttypes.models import ContentType
        ct = ContentType.objects.get_for_model(Post)
        return Like.objects.filter(
            user=request.user, content_type=ct, object_id=obj.id
        ).exists()


class PostDetailSerializer(PostListSerializer):
    """
    Full post detail serializer — includes reply thread and
    parent post info.
    """

    parent_post_detail = serializers.SerializerMethodField()
    recent_replies = serializers.SerializerMethodField()

    class Meta(PostListSerializer.Meta):
        fields = PostListSerializer.Meta.fields + [
            "parent_post_detail", "recent_replies", "updated_at",
        ]

    def get_parent_post_detail(self, obj):
        """Include parent post data for replies and quote reposts."""
        if obj.parent_post and not obj.parent_post.is_deleted:
            return PostListSerializer(
                obj.parent_post,
                context=self.context,
            ).data
        return None

    def get_recent_replies(self, obj):
        """Include the 3 most recent replies for the post detail view."""
        replies = (
            obj.replies.filter(is_deleted=False)
            .select_related("author")
            .prefetch_related("media")[:3]
        )
        return PostListSerializer(
            replies, many=True, context=self.context
        ).data

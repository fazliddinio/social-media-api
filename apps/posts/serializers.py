from rest_framework import serializers

from apps.users.serializers import UserSummarySerializer
from common.images import UploadedImageField

from . import services
from .models import Post, PostImage

MAX_IMAGES = 4


class PostImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = PostImage
        fields = ["file", "width", "height"]
        read_only_fields = fields


class EmbeddedPostSerializer(serializers.ModelSerializer):
    """A post as it appears inside a repost or quote."""

    kind = serializers.ChoiceField(choices=Post.Kind.choices, read_only=True)
    author = UserSummarySerializer(read_only=True)
    images = PostImageSerializer(many=True, read_only=True)
    liked = serializers.BooleanField(read_only=True, help_text="Whether you like this post.")

    class Meta:
        model = Post
        fields = [
            "id",
            "kind",
            "author",
            "content",
            "images",
            "visibility",
            "like_count",
            "comment_count",
            "repost_count",
            "liked",
            "created_at",
            "edited_at",
        ]
        read_only_fields = fields


class PostSerializer(EmbeddedPostSerializer):
    repost_of = EmbeddedPostSerializer(
        read_only=True,
        allow_null=True,
        help_text="The original. Null if there is none, or if you can no longer see it.",
    )

    class Meta(EmbeddedPostSerializer.Meta):
        fields = [*EmbeddedPostSerializer.Meta.fields, "repost_of"]
        read_only_fields = fields


class QuotablePostField(serializers.PrimaryKeyRelatedField):
    def get_queryset(self):
        return Post.objects.visible_to(self.context["request"].user)

    def to_internal_value(self, data):
        return shareable(super().to_internal_value(data))


def shareable(post):
    """What gets shared is the original, and only if everyone could already see it."""
    if post.kind == Post.Kind.REPOST:
        post = post.repost_of
    if post.visibility != Post.Visibility.PUBLIC or post.author.is_private:
        raise serializers.ValidationError("Only public posts can be shared.")
    return post


class PostCreateSerializer(serializers.ModelSerializer):
    repost_of = QuotablePostField(
        required=False, help_text="Quote this post. To repost without a comment, use /repost/."
    )
    images = serializers.ListField(
        child=UploadedImageField(), required=False, max_length=MAX_IMAGES, write_only=True
    )

    class Meta:
        model = Post
        fields = ["content", "visibility", "repost_of", "images"]

    def validate(self, attrs):
        if not attrs.get("content"):
            if attrs.get("repost_of"):
                raise serializers.ValidationError({"content": "A quote needs a comment."})
            if not attrs.get("images"):
                raise serializers.ValidationError({"content": "Write something or add an image."})
        return attrs

    def create(self, validated_data):
        return services.create_post(author=self.context["request"].user, **validated_data)


class PostUpdateSerializer(serializers.ModelSerializer):
    class Meta:
        model = Post
        fields = ["content", "visibility"]

    def validate(self, attrs):
        if self.instance.kind == Post.Kind.REPOST:
            raise serializers.ValidationError({"detail": "A repost cannot be edited."})
        if attrs.get("content") == "" and (
            self.instance.kind == Post.Kind.QUOTE or not self.instance.images.exists()
        ):
            raise serializers.ValidationError({"content": "This post cannot be empty."})
        return attrs

    def update(self, post, validated_data):
        return services.edit_post(post, **validated_data) if validated_data else post


class DailyLikesSerializer(serializers.Serializer):
    date = serializers.DateField()
    likes = serializers.IntegerField()


class PostStatsSerializer(serializers.ModelSerializer):
    likes_by_day = DailyLikesSerializer(many=True, help_text="The last 7 days, oldest first.")

    class Meta:
        model = Post
        fields = ["like_count", "comment_count", "repost_count", "likes_by_day"]
        read_only_fields = fields


class MyStatsSerializer(serializers.Serializer):
    posts = serializers.IntegerField()
    likes_received = serializers.IntegerField()
    comments_received = serializers.IntegerField()
    reposts_received = serializers.IntegerField()
    top_post = serializers.UUIDField(allow_null=True, help_text="Your most liked post.")

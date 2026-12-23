from django.conf import settings
from django.contrib.auth.models import AnonymousUser
from django.db import models
from django.db.models import Exists, OuterRef, Prefetch, Q, Value

from apps.relationships.models import Block, Follow
from common.models import CreatedAtModel, SoftDeleteModel, UUIDModel


class PostQuerySet(models.QuerySet):
    """The only place that decides who can see a post. Every endpoint starts from visible_to()."""

    def visible_to(self, viewer):
        # A plain repost has nothing of its own to show, so it disappears along with its original.
        originals = Post.objects.all()._readable_by(viewer).filter(pk=OuterRef("repost_of"))
        return self._readable_by(viewer).filter(
            ~Q(content="") | Q(repost_of__isnull=True) | Exists(originals)
        )

    def public(self):
        return self.visible_to(AnonymousUser())

    def _readable_by(self, viewer):
        posts = self.filter(deleted_at__isnull=True, author__is_active=True)
        public = Q(visibility=Post.Visibility.PUBLIC, author__is_private=False)
        if viewer.is_anonymous:
            return posts.filter(public)

        follows_author = Follow.objects.filter(
            follower=viewer, followed=OuterRef("author"), status=Follow.Status.ACCEPTED
        )
        shared_with_followers = ~Q(visibility=Post.Visibility.PRIVATE) & Exists(follows_author)
        return posts.filter(
            Q(author=viewer) | public | shared_with_followers,
            ~Exists(Block.objects.between(viewer, OuterRef("author"))),
        )

    def for_api(self, viewer):
        """visible_to() plus everything the serializer needs, in a fixed number of queries."""
        originals = Post.objects.all()._readable_by(viewer)._with_details(viewer)
        return (
            self.visible_to(viewer)
            ._with_details(viewer)
            .prefetch_related(Prefetch("repost_of", queryset=originals))
        )

    def _with_details(self, viewer):
        if viewer.is_anonymous:
            liked = Value(False)
        else:
            liked = Exists(viewer.likes.filter(post=OuterRef("pk")))
        return self.annotate(liked=liked).select_related("author").prefetch_related("images")


class Post(UUIDModel, CreatedAtModel, SoftDeleteModel):
    class Visibility(models.TextChoices):
        PUBLIC = "public"
        FOLLOWERS = "followers"
        PRIVATE = "private", "Only me"

    class Kind(models.TextChoices):
        POST = "post"
        REPOST = "repost"
        QUOTE = "quote"

    author = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="posts"
    )
    content = models.TextField(max_length=280, blank=True)
    visibility = models.CharField(
        max_length=10, choices=Visibility.choices, default=Visibility.PUBLIC
    )
    repost_of = models.ForeignKey(
        "self", on_delete=models.SET_NULL, null=True, blank=True, related_name="reposts"
    )
    hashtags = models.ManyToManyField("Hashtag", related_name="posts", blank=True)
    edited_at = models.DateTimeField(null=True, blank=True, editable=False)

    # Kept up to date by the services in this app, apps.likes and apps.comments.
    like_count = models.PositiveIntegerField(default=0, editable=False)
    comment_count = models.PositiveIntegerField(default=0, editable=False)
    repost_count = models.PositiveIntegerField(default=0, editable=False)

    objects = PostQuerySet.as_manager()

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["author", "repost_of"],
                condition=Q(content="", deleted_at__isnull=True),
                name="repost_once",
            ),
        ]
        indexes = [
            models.Index(fields=["author", "-created_at"]),
            models.Index(fields=["-created_at"]),
        ]

    def __str__(self):
        return f"{self.get_kind_display()} {self.pk}"

    def get_kind_display(self):
        return self.kind.label

    @property
    def kind(self):
        if self.repost_of_id is None:
            return self.Kind.POST
        return self.Kind.QUOTE if self.content else self.Kind.REPOST


def post_image_path(image, filename):
    return f"posts/{filename}"


class PostImage(models.Model):
    post = models.ForeignKey(Post, on_delete=models.CASCADE, related_name="images")
    file = models.ImageField(upload_to=post_image_path, width_field="width", height_field="height")
    width = models.PositiveIntegerField(editable=False)
    height = models.PositiveIntegerField(editable=False)

    class Meta:
        ordering = ["id"]

    def __str__(self):
        return self.file.name


class Hashtag(models.Model):
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return f"#{self.name}"

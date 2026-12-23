from django.contrib import admin
from .models import Post, Media


class MediaInline(admin.TabularInline):
    model = Media
    extra = 0


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "post_type", "visibility", "like_count", "is_deleted", "created_at")
    list_filter = ("post_type", "visibility", "is_deleted", "created_at")
    search_fields = ("content", "author__username")
    inlines = [MediaInline]
    raw_id_fields = ("author", "parent_post")


@admin.register(Media)
class MediaAdmin(admin.ModelAdmin):
    list_display = ("id", "post", "media_type", "created_at")
    list_filter = ("media_type",)

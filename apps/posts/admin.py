from django.contrib import admin

from .models import Hashtag, Post, PostImage


class PostImageInline(admin.TabularInline):
    model = PostImage
    extra = 0


@admin.register(Post)
class PostAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "kind", "visibility", "like_count", "created_at", "deleted_at"]
    list_filter = ["visibility"]
    list_select_related = ["author"]
    search_fields = ["content", "author__username"]
    raw_id_fields = ["author", "repost_of", "hashtags"]
    inlines = [PostImageInline]


admin.site.register(Hashtag)

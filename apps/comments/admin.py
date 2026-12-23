from django.contrib import admin
from .models import Comment


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ("id", "author", "post", "depth", "like_count", "is_deleted", "created_at")
    list_filter = ("depth", "is_deleted")
    search_fields = ("content", "author__username")
    raw_id_fields = ("author", "post", "parent_comment")

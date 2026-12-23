from django.contrib import admin

from .models import Comment


@admin.register(Comment)
class CommentAdmin(admin.ModelAdmin):
    list_display = ["id", "author", "post", "like_count", "created_at", "deleted_at"]
    list_select_related = ["author", "post"]
    search_fields = ["content", "author__username"]
    raw_id_fields = ["author", "post", "parent"]

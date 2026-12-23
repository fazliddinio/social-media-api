from django.contrib import admin
from django.contrib.auth.admin import UserAdmin as DjangoUserAdmin

from .models import User


@admin.register(User)
class UserAdmin(DjangoUserAdmin):
    list_display = ["username", "email", "is_active", "is_private", "email_verified", "created_at"]
    list_filter = ["is_active", "is_staff", "is_private", "email_verified"]
    search_fields = ["username", "email", "display_name"]
    ordering = ["-created_at"]
    readonly_fields = ["created_at", "last_login", "followers_count", "following_count"]
    fieldsets = [
        (None, {"fields": ["email", "username", "password"]}),
        ("Profile", {"fields": ["display_name", "bio", "website", "avatar", "is_private"]}),
        ("Status", {"fields": ["is_active", "email_verified", "is_staff", "is_superuser"]}),
        ("Activity", {"fields": readonly_fields}),
    ]
    add_fieldsets = [(None, {"fields": ["email", "username", "password1", "password2"]})]

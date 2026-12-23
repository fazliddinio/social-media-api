from django.contrib import admin
from django.contrib.auth import get_user_model
from django.contrib.auth.admin import UserAdmin as BaseUserAdmin

User = get_user_model()


@admin.register(User)
class CustomUserAdmin(BaseUserAdmin):
    list_display = ("username", "email", "display_name", "is_verified", "is_active", "created_at")
    list_filter = ("is_verified", "is_private", "is_email_verified", "is_active", "is_staff")
    search_fields = ("username", "email", "display_name")
    ordering = ("-created_at",)

    fieldsets = (
        (None, {"fields": ("email", "username", "password")}),
        ("Profile", {"fields": ("display_name", "bio", "avatar", "cover_image", "website_url", "date_of_birth")}),
        ("Status", {"fields": ("is_verified", "is_email_verified", "is_private")}),
        ("Counters", {"fields": ("followers_count", "following_count", "posts_count")}),
        ("Permissions", {"fields": ("is_active", "is_staff", "is_superuser", "groups", "user_permissions")}),
        ("Dates", {"fields": ("last_active", "created_at", "updated_at")}),
    )
    readonly_fields = ("created_at", "updated_at", "last_active")

    add_fieldsets = (
        (
            None,
            {
                "classes": ("wide",),
                "fields": ("email", "username", "password1", "password2"),
            },
        ),
    )

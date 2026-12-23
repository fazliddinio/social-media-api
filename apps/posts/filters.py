"""
Custom filters for the Posts app.
"""

import django_filters
from django.utils import timezone
from datetime import timedelta

from .models import Post


class PostFilter(django_filters.FilterSet):
    """
    Advanced filter for posts — supports trending, media-only,
    date ranges, and engagement thresholds.
    """

    # Boolean filter for posts with media attachments
    has_media = django_filters.BooleanFilter(
        method="filter_has_media",
        label="Has media attachments",
    )

    # Trending: posts from last 24h sorted by engagement
    trending = django_filters.BooleanFilter(
        method="filter_trending",
        label="Trending posts (last 24h, high engagement)",
    )

    # Date range filters
    created_after = django_filters.DateTimeFilter(
        field_name="created_at", lookup_expr="gte"
    )
    created_before = django_filters.DateTimeFilter(
        field_name="created_at", lookup_expr="lte"
    )

    # Minimum engagement
    min_likes = django_filters.NumberFilter(
        field_name="like_count", lookup_expr="gte"
    )

    class Meta:
        model = Post
        fields = {
            "author__username": ["exact"],
            "post_type": ["exact", "in"],
            "visibility": ["exact"],
        }

    def filter_has_media(self, queryset, name, value):
        if value:
            return queryset.filter(media__isnull=False).distinct()
        return queryset.filter(media__isnull=True)

    def filter_trending(self, queryset, name, value):
        if value:
            last_24h = timezone.now() - timedelta(hours=24)
            return (
                queryset.filter(
                    created_at__gte=last_24h,
                    visibility="public",
                )
                .order_by("-like_count", "-comment_count", "-created_at")
            )
        return queryset

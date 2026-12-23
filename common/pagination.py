"""
Custom pagination classes.

WHY three pagination types:
1. PageNumberPagination — simple, shareable URLs (?page=3), great for browsable lists.
2. LimitOffsetPagination — flexible client control (?limit=10&offset=30), good for search.
3. CursorPagination — stable ordering even with real-time inserts, perfect for feeds.

Each endpoint uses the pagination type that best fits its access pattern.
"""

from collections import OrderedDict

from rest_framework.pagination import (
    CursorPagination,
    LimitOffsetPagination,
    PageNumberPagination,
)
from rest_framework.response import Response


class StandardPagination(PageNumberPagination):
    """
    Default pagination for most list endpoints.
    Usage: /api/v1/users/?page=2&page_size=10
    """

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

    def get_paginated_response(self, data):
        return Response(
            OrderedDict(
                [
                    ("count", self.page.paginator.count),
                    ("next", self.get_next_link()),
                    ("previous", self.get_previous_link()),
                    ("results", data),
                ]
            )
        )


class LimitOffsetSearchPagination(LimitOffsetPagination):
    """
    For search/explore endpoints where the client controls page size.
    Usage: /api/v1/search/?limit=10&offset=30
    """

    default_limit = 20
    max_limit = 100


class FeedCursorPagination(CursorPagination):
    """
    Cursor-based pagination for feeds and notifications.

    WHY cursor pagination for feeds:
    - Page numbers become unreliable when new posts are inserted
      (causes duplicates/skips). Cursors use an opaque pointer
      based on the ordering field, making them stable under inserts.
    - Perfect for infinite-scroll UIs.

    The cursor is an encoded timestamp — newer items never shift
    the position of older ones.
    """

    page_size = 20
    ordering = "-created_at"
    cursor_query_param = "cursor"

    def get_paginated_response(self, data):
        next_link = self.get_next_link()
        prev_link = self.get_previous_link()

        # Extract cursor token from the full URL for a cleaner response
        next_cursor = None
        if next_link:
            from urllib.parse import parse_qs, urlparse
            parsed = urlparse(next_link)
            next_cursor = parse_qs(parsed.query).get("cursor", [None])[0]

        return Response(
            OrderedDict(
                [
                    ("next_cursor", next_cursor),
                    ("has_more", next_link is not None),
                    ("results", data),
                ]
            )
        )


class NotificationPagination(FeedCursorPagination):
    """Cursor pagination for notifications with smaller page size."""

    page_size = 15
    ordering = "-created_at"

from rest_framework.pagination import CursorPagination, PageNumberPagination


class NewestFirstPagination(CursorPagination):
    """For timelines. A cursor stays correct while new rows keep arriving at the top."""

    ordering = ("-created_at", "-id")
    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100


class OldestFirstPagination(NewestFirstPagination):
    ordering = ("created_at", "id")


class RankedPagination(PageNumberPagination):
    """For lists sorted by something other than time, where a cursor does not apply."""

    page_size = 20
    page_size_query_param = "page_size"
    max_page_size = 100

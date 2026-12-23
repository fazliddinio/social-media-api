from django.db import connection
from django.http import JsonResponse


def health(request):
    """Used by the container health check: answers only if the database does."""
    with connection.cursor() as cursor:
        cursor.execute("SELECT 1")
    return JsonResponse({"status": "ok"})


class ChildListMixin:
    """For lists that live under a parent, such as /posts/{id}/comments/.

    Views implement get_children(), which looks the parent up and may answer 404. The API schema is
    generated without a real parent, so in that case the empty class-level queryset is used.
    """

    def get_queryset(self):
        if getattr(self, "swagger_fake_view", False):
            return self.queryset.none()
        return self.get_children()

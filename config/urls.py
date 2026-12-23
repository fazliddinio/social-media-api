from django.conf import settings
from django.conf.urls.static import static
from django.contrib import admin
from django.urls import include, path
from drf_spectacular.views import SpectacularAPIView, SpectacularSwaggerView

from common.views import health

api_v1 = [
    path("auth/", include("apps.users.urls.auth")),
    path("users/", include("apps.relationships.urls")),
    path("users/", include("apps.users.urls.users")),
    path("posts/", include("apps.comments.urls.posts")),
    path("posts/", include("apps.posts.urls")),
    path("comments/", include("apps.comments.urls.comments")),
    path("", include("apps.feed.urls")),
    path("notifications/", include("apps.notifications.urls")),
]

urlpatterns = [
    path("admin/", admin.site.urls),
    path("healthz/", health, name="health"),
    path("api/v1/", include(api_v1)),
    path("api/schema/", SpectacularAPIView.as_view(), name="schema"),
    path("api/docs/", SpectacularSwaggerView.as_view(url_name="schema"), name="docs"),
    *static(settings.MEDIA_URL, document_root=settings.MEDIA_ROOT),  # does nothing unless DEBUG
]

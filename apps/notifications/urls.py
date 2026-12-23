from django.urls import path

from . import views

urlpatterns = [
    path("", views.NotificationListView.as_view(), name="notification-list"),
    path("unread-count/", views.UnreadCountView.as_view(), name="unread-count"),
    path("read/", views.ReadAllView.as_view(), name="read-all"),
    path("<int:pk>/read/", views.ReadNotificationView.as_view(), name="notification-read"),
]

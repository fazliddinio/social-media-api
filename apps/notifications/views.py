from django.utils import timezone
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.generics import GenericAPIView, ListAPIView
from rest_framework.response import Response

from .models import Notification
from .serializers import NotificationSerializer, UnreadCountSerializer


class MyNotificationsMixin:
    serializer_class = NotificationSerializer
    queryset = Notification.objects.all()

    def get_queryset(self):
        if self.request.user.is_anonymous:
            return Notification.objects.none()
        return Notification.objects.for_user(self.request.user)


@extend_schema(tags=["Notifications"], summary="List your notifications")
class NotificationListView(MyNotificationsMixin, ListAPIView):
    def get_queryset(self):
        return super().get_queryset().select_related("actor")


class UnreadCountView(MyNotificationsMixin, GenericAPIView):
    serializer_class = UnreadCountSerializer

    @extend_schema(tags=["Notifications"], summary="Count unread notifications")
    def get(self, request):
        return Response(self.get_serializer({"unread": self.get_queryset().unread().count()}).data)


class ReadNotificationView(MyNotificationsMixin, GenericAPIView):
    @extend_schema(
        tags=["Notifications"], summary="Mark one as read", request=None, responses={204: None}
    )
    def put(self, request, pk):
        notification = self.get_object()
        if notification.read_at is None:
            notification.read_at = timezone.now()
            notification.save(update_fields=["read_at"])
        return Response(status=status.HTTP_204_NO_CONTENT)


class ReadAllView(MyNotificationsMixin, GenericAPIView):
    @extend_schema(
        operation_id="notifications_read_all",
        tags=["Notifications"],
        summary="Mark all as read",
        request=None,
        responses={204: None},
    )
    def put(self, request):
        self.get_queryset().unread().update(read_at=timezone.now())
        return Response(status=status.HTTP_204_NO_CONTENT)

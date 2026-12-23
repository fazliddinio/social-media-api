"""
Notification views — list, mark-as-read, unread count.
"""

from django.core.cache import cache
from rest_framework import status
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.generics import ListAPIView
from drf_spectacular.utils import extend_schema

from common.pagination import NotificationPagination
from common.utils import cache_key_unread_notifications

from .models import Notification
from .serializers import NotificationSerializer


class NotificationListView(ListAPIView):
    """
    List authenticated user's notifications.
    Unread notifications appear first, then recent ones.
    Includes unread_count in response metadata.
    """

    serializer_class = NotificationSerializer
    permission_classes = [IsAuthenticated]
    pagination_class = NotificationPagination

    def get_queryset(self):
        return (
            Notification.objects.filter(recipient=self.request.user)
            .select_related("sender")
            .order_by("is_read", "-created_at")
        )

    @extend_schema(summary="List notifications", tags=["Notifications"])
    def get(self, request, *args, **kwargs):
        response = super().get(request, *args, **kwargs)
        # Add unread_count to metadata
        unread_count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).count()
        if hasattr(response, "data") and isinstance(response.data, dict):
            response.data["unread_count"] = unread_count
        return response


class NotificationReadView(APIView):
    """Mark a single notification as read."""

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Mark notification as read", tags=["Notifications"])
    def patch(self, request, notification_id):
        try:
            notification = Notification.objects.get(
                id=notification_id, recipient=request.user
            )
        except Notification.DoesNotExist:
            return Response(
                {"detail": "Notification not found."},
                status=status.HTTP_404_NOT_FOUND,
            )

        notification.is_read = True
        notification.save(update_fields=["is_read"])

        # Invalidate unread count cache
        cache.delete(cache_key_unread_notifications(str(request.user.id)))

        return Response(
            NotificationSerializer(notification).data,
            status=status.HTTP_200_OK,
        )


class NotificationReadAllView(APIView):
    """
    Bulk mark ALL notifications as read.

    WHY .update() instead of a loop: Queryset.update() runs a single
    SQL UPDATE statement. Looping and saving each notification would
    run N separate UPDATE queries — much slower for large notification lists.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Mark all notifications as read", tags=["Notifications"])
    def post(self, request):
        updated_count = Notification.objects.filter(
            recipient=request.user, is_read=False
        ).update(is_read=True)

        # Invalidate unread count cache
        cache.delete(cache_key_unread_notifications(str(request.user.id)))

        return Response(
            {"detail": f"Marked {updated_count} notifications as read."},
            status=status.HTTP_200_OK,
        )


class UnreadCountView(APIView):
    """
    Lightweight endpoint for badge counter.

    Cached with 30-second TTL — frequent polling from the frontend
    shouldn't hit the database every time.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Get unread notification count", tags=["Notifications"])
    def get(self, request):
        cache_key = cache_key_unread_notifications(str(request.user.id))
        count = cache.get(cache_key)

        if count is None:
            count = Notification.objects.filter(
                recipient=request.user, is_read=False
            ).count()
            cache.set(cache_key, count, timeout=30)

        return Response({"unread_count": count})

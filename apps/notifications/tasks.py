"""
Celery tasks for notification operations.
"""

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=30)
def send_notification(self, recipient_id, sender_id, notification_type, object_id=None, content_type_id=None):
    """
    Create a notification record and invalidate the unread count cache.

    Triggered by signals (post like, new follower, new comment, etc.).
    Runs async to keep the triggering action fast.
    """
    try:
        from django.contrib.auth import get_user_model
        from django.contrib.contenttypes.models import ContentType
        from django.core.cache import cache
        from common.utils import cache_key_unread_notifications
        from apps.notifications.models import Notification

        User = get_user_model()
        recipient = User.objects.get(id=recipient_id)
        sender = User.objects.get(id=sender_id)

        content_object = None
        if object_id and content_type_id:
            ct = ContentType.objects.get(id=content_type_id)
            content_object = ct.get_object_for_this_type(pk=object_id)

        Notification.create_notification(
            recipient=recipient,
            sender=sender,
            notification_type=notification_type,
            content_object=content_object,
        )

        # Invalidate unread count cache
        cache.delete(cache_key_unread_notifications(str(recipient_id)))

        logger.info(
            "Notification sent: %s → %s (%s)",
            sender.username,
            recipient.username,
            notification_type,
        )

    except Exception as exc:
        logger.error("Failed to send notification: %s", exc)
        raise self.retry(exc=exc)


@shared_task
def send_daily_digest_emails():
    """
    Periodic task: Send daily email digest of missed notifications.
    Runs daily at 8AM UTC via Celery Beat.
    """
    from django.contrib.auth import get_user_model
    from apps.notifications.models import Notification
    from django.utils import timezone
    from datetime import timedelta

    User = get_user_model()
    yesterday = timezone.now() - timedelta(days=1)

    # Find users with unread notifications from the last 24h
    users_with_unread = (
        Notification.objects.filter(is_read=False, created_at__gte=yesterday)
        .values_list("recipient_id", flat=True)
        .distinct()
    )

    for user_id in users_with_unread:
        try:
            user = User.objects.get(id=user_id)
            unread_count = Notification.objects.filter(
                recipient=user, is_read=False, created_at__gte=yesterday
            ).count()

            send_mail(
                subject=f"You have {unread_count} new notifications",
                message=(
                    f"Hi {user.display_name or user.username},\n\n"
                    f"You have {unread_count} unread notifications from today.\n"
                    f"Check them out at {settings.FRONTEND_URL}/notifications\n"
                ),
                from_email=settings.DEFAULT_FROM_EMAIL,
                recipient_list=[user.email],
                fail_silently=True,
            )
        except Exception as exc:
            logger.error("Failed to send digest to user %s: %s", user_id, exc)

    logger.info("Sent daily digest to %d users", len(users_with_unread))

from datetime import timedelta

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.db.models import Count, Q
from django.utils import timezone

User = get_user_model()


@shared_task
def send_daily_digests():
    """Queue one email per person, so a failure for one of them does not stop the rest."""
    since = timezone.now() - timedelta(days=1)
    recent = Q(notifications__read_at__isnull=True, notifications__created_at__gte=since)
    users = (
        User.objects.filter(is_active=True, email_verified=True)
        .annotate(unread=Count("notifications", filter=recent))
        .filter(unread__gt=0)
    )
    for user in users.iterator():
        send_digest.delay(user.email, user.username, user.unread)


@shared_task
def send_digest(email, username, unread):
    noun = "notification" if unread == 1 else "notifications"
    send_mail(
        subject=f"You have {unread} unread {noun}",
        message=f"Hi @{username},\n\nSee what you missed: {settings.FRONTEND_URL}/notifications\n",
        from_email=None,
        recipient_list=[email],
    )

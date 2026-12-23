"""
Celery tasks for user-related async operations.

WHY async: Email sending is slow (network I/O). Doing it synchronously
in the request-response cycle would make the API feel sluggish.
Celery offloads this to a background worker.
"""

import logging

from celery import shared_task
from django.conf import settings
from django.core.mail import send_mail

from common.utils import generate_signed_token

logger = logging.getLogger(__name__)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_verification_email(self, user_id: str):
    """
    Send email verification link to newly registered user.

    WHY shared_task: Makes this task available to any Celery worker
    in the cluster, not tied to a specific app instance.
    """
    try:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        user = User.objects.get(id=user_id)

        # Generate a signed, time-limited token
        token = generate_signed_token(
            {"user_id": str(user.id), "purpose": "email_verification"}
        )
        verification_url = f"{settings.FRONTEND_URL}/verify-email?token={token}"

        send_mail(
            subject="Verify your email address",
            message=f"Hi {user.display_name or user.username},\n\n"
            f"Please verify your email by clicking this link:\n{verification_url}\n\n"
            f"This link expires in 24 hours.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        logger.info("Verification email sent to %s", user.email)

    except Exception as exc:
        logger.error("Failed to send verification email to user %s: %s", user_id, exc)
        raise self.retry(exc=exc)


@shared_task(bind=True, max_retries=3, default_retry_delay=60)
def send_password_reset_email(self, user_id: str, token: str):
    """Send password reset link."""
    try:
        from django.contrib.auth import get_user_model

        User = get_user_model()
        user = User.objects.get(id=user_id)

        reset_url = f"{settings.FRONTEND_URL}/reset-password?token={token}"

        send_mail(
            subject="Reset your password",
            message=f"Hi {user.display_name or user.username},\n\n"
            f"Click here to reset your password:\n{reset_url}\n\n"
            f"This link expires in 24 hours.\n"
            f"If you didn't request this, ignore this email.",
            from_email=settings.DEFAULT_FROM_EMAIL,
            recipient_list=[user.email],
            fail_silently=False,
        )
        logger.info("Password reset email sent to %s", user.email)

    except Exception as exc:
        logger.error("Failed to send password reset email: %s", exc)
        raise self.retry(exc=exc)


@shared_task
def cleanup_expired_tokens():
    """
    Periodic task: Clean up expired/blacklisted JWT tokens from the database.
    Runs hourly via Celery Beat.
    """
    from rest_framework_simplejwt.token_blacklist.models import OutstandingToken
    from django.utils import timezone

    # Delete tokens that are past their expiry date
    expired_count, _ = OutstandingToken.objects.filter(
        expires_at__lt=timezone.now()
    ).delete()
    logger.info("Cleaned up %d expired tokens", expired_count)

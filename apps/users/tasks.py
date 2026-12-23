from smtplib import SMTPException

from celery import shared_task
from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.mail import send_mail
from django.core.management import call_command

from .tokens import make_email_token, make_reset_token

User = get_user_model()

RETRY = {"autoretry_for": (SMTPException, OSError), "retry_backoff": True, "max_retries": 5}


@shared_task(**RETRY)
def send_verification_email(user_id):
    user = User.objects.get(pk=user_id)
    link = f"{settings.FRONTEND_URL}/verify-email?token={make_email_token(user)}"
    send_mail(
        subject="Confirm your email address",
        message=f"Hi @{user.username},\n\nConfirm your email within 24 hours:\n{link}\n",
        from_email=None,
        recipient_list=[user.email],
    )


@shared_task(**RETRY)
def send_password_reset_email(user_id):
    user = User.objects.get(pk=user_id)
    link = f"{settings.FRONTEND_URL}/reset-password?user={user.pk}&token={make_reset_token(user)}"
    send_mail(
        subject="Reset your password",
        message=(
            f"Hi @{user.username},\n\nSet a new password within one hour:\n{link}\n\n"
            "If you did not ask for this, you can ignore this email.\n"
        ),
        from_email=None,
        recipient_list=[user.email],
    )


@shared_task
def flush_expired_tokens():
    call_command("flushexpiredtokens")

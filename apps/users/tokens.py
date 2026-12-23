from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core import signing
from django.core.exceptions import ValidationError
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

User = get_user_model()

EMAIL_SALT = "email-verification"
EMAIL_MAX_AGE = 60 * 60 * 24  # seconds


def make_email_token(user):
    return signing.dumps({"id": str(user.pk), "email": user.email}, salt=EMAIL_SALT)


def user_from_email_token(token):
    try:
        data = signing.loads(token, salt=EMAIL_SALT, max_age=EMAIL_MAX_AGE)
    except signing.BadSignature:
        return None
    return User.objects.filter(pk=data["id"], email=data["email"], is_active=True).first()


def make_reset_token(user):
    """Django's token depends on the current password, so it stops working once it has been used."""
    return default_token_generator.make_token(user)


def user_from_reset_token(user_id, token):
    try:
        user = User.objects.filter(pk=user_id, is_active=True).first()
    except ValidationError:
        return None
    return user if user and default_token_generator.check_token(user, token) else None


def revoke_sessions(user):
    """Block every refresh token the user holds, on every device."""
    tokens = OutstandingToken.objects.filter(user=user, blacklistedtoken__isnull=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token=token) for token in tokens], ignore_conflicts=True
    )

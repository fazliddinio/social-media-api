"""
Shared utility functions used across multiple apps.
"""

import bleach
from django.core import signing
from django.conf import settings


# ── HTML Sanitization ────────────────────────────────
# WHY bleach: User-generated content should NEVER contain raw HTML.
# This prevents XSS attacks while allowing safe text content.

ALLOWED_TAGS = []  # No HTML tags allowed in posts/comments
ALLOWED_ATTRIBUTES = {}


def sanitize_content(text: str) -> str:
    """Strip all HTML tags from user-generated content."""
    return bleach.clean(text, tags=ALLOWED_TAGS, attributes=ALLOWED_ATTRIBUTES, strip=True)


# ── Token Generation (email verification, password reset) ──

def generate_signed_token(data: dict, max_age: int = 86400) -> str:
    """
    Generate a time-limited signed token using Django's signing framework.

    WHY Django signing instead of custom JWT: Django's signing module
    handles serialization, compression, timestamping, and cryptographic
    signing. No need to reinvent the wheel for server-side tokens.

    Args:
        data: Dictionary to encode in the token
        max_age: Token validity in seconds (default: 24 hours)
    """
    return signing.dumps(data, salt=settings.SECRET_KEY)


def verify_signed_token(token: str, max_age: int = 86400) -> dict | None:
    """
    Verify and decode a signed token.

    Returns the decoded data dict, or None if the token is invalid/expired.
    """
    try:
        return signing.loads(token, salt=settings.SECRET_KEY, max_age=max_age)
    except (signing.BadSignature, signing.SignatureExpired):
        return None


# ── Cache key builders ───────────────────────────────
# WHY centralized cache keys: Prevents typos and ensures
# consistent key formatting across the codebase.

def cache_key_user_profile(user_id: str) -> str:
    return f"user:profile:{user_id}"


def cache_key_feed(user_id: str, cursor: str = "") -> str:
    return f"feed:{user_id}:cursor:{cursor}"


def cache_key_explore_feed() -> str:
    return "explore:feed"


def cache_key_post_detail(post_id: str) -> str:
    return f"post:detail:{post_id}"


def cache_key_unread_notifications(user_id: str) -> str:
    return f"notif:unread:{user_id}"


def cache_key_trending_hashtags() -> str:
    return "trending:hashtags"

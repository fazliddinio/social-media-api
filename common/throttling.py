"""
Custom throttling classes backed by Redis.

WHY per-endpoint throttles: Global rate limits alone can't prevent
abuse of specific expensive operations. A user who posts 100 times
per minute is a spammer even if they're under the global 1000/hour limit.
"""

from rest_framework.throttling import AnonRateThrottle as BaseAnonRateThrottle
from rest_framework.throttling import UserRateThrottle as BaseUserRateThrottle
from rest_framework.throttling import SimpleRateThrottle


class AnonRateThrottle(BaseAnonRateThrottle):
    """100 requests/hour for unauthenticated users (IP-based)."""
    rate = "100/hour"


class UserRateThrottle(BaseUserRateThrottle):
    """1000 requests/hour for authenticated users."""
    rate = "1000/hour"


class BurstRateThrottle(SimpleRateThrottle):
    """60 requests/minute — prevents sudden bursts from any single user."""
    scope = "burst"
    rate = "60/min"

    def get_cache_key(self, request, view):
        if request.user and request.user.is_authenticated:
            return self.cache_format % {
                "scope": self.scope,
                "ident": request.user.pk,
            }
        return self.get_ident(request)


class PostCreateThrottle(SimpleRateThrottle):
    """Max 10 posts per hour — prevents spam posting."""
    scope = "post_create"
    rate = "10/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": request.user.pk,
        }


class LoginThrottle(SimpleRateThrottle):
    """
    Max 5 login attempts per 15 minutes — brute-force protection.

    WHY IP-based: Login requests come from unauthenticated users,
    so we can only throttle by IP address.
    """
    scope = "login"
    rate = "5/15min"

    # Override parse_rate to handle the custom '15min' format
    def parse_rate(self, rate):
        if rate is None:
            return (None, None)
        num, period = rate.split("/")
        num_requests = int(num)
        # Handle periods like '15min'
        if period.endswith("min"):
            minutes = int(period[:-3]) if period[:-3] else 1
            duration = minutes * 60
        elif period == "sec":
            duration = 1
        elif period == "min":
            duration = 60
        elif period == "hour":
            duration = 3600
        elif period == "day":
            duration = 86400
        else:
            duration = int(period)
        return (num_requests, duration)

    def get_cache_key(self, request, view):
        return self.cache_format % {
            "scope": self.scope,
            "ident": self.get_ident(request),
        }


class LikeThrottle(SimpleRateThrottle):
    """Max 100 likes per hour — bot prevention."""
    scope = "like"
    rate = "100/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": request.user.pk,
        }


class FollowThrottle(SimpleRateThrottle):
    """Max 50 follows per hour — prevents mass-follow bots."""
    scope = "follow"
    rate = "50/hour"

    def get_cache_key(self, request, view):
        if not request.user or not request.user.is_authenticated:
            return None
        return self.cache_format % {
            "scope": self.scope,
            "ident": request.user.pk,
        }

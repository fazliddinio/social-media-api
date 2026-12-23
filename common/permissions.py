"""
Custom permission classes for fine-grained access control.

WHY custom permissions: DRF's built-in permissions (IsAuthenticated,
IsAdminUser, etc.) are too broad. Real apps need object-level and
conditional permissions (e.g., "only post owner can delete",
"only followers can view private accounts").
"""

from rest_framework.permissions import BasePermission, SAFE_METHODS


class IsOwnerOrReadOnly(BasePermission):
    """
    Allow any user to read (GET, HEAD, OPTIONS), but only the
    object owner can modify (PUT, PATCH, DELETE).

    Requires the view's object to have an `author` or `user` attribute.
    """

    def has_object_permission(self, request, view, obj):
        # Read permissions are allowed for any request
        if request.method in SAFE_METHODS:
            return True

        # Write permissions only for the owner
        # Support both 'author' (posts, comments) and 'user' (profiles) attrs
        owner = getattr(obj, "author", None) or getattr(obj, "user", None) or obj
        return owner == request.user


class IsVerifiedUser(BasePermission):
    """
    Only email-verified users can create content (posts, comments).

    WHY: Prevents spam accounts from posting before verifying
    their email address. A common anti-abuse pattern.
    """

    message = "You must verify your email address before performing this action."

    def has_permission(self, request, view):
        if request.method in SAFE_METHODS:
            return True
        return (
            request.user
            and request.user.is_authenticated
            and request.user.is_email_verified
        )


class IsFollowerOrPublicAccount(BasePermission):
    """
    Can view a user's content only if their account is public
    OR the requesting user is an accepted follower.

    Applied at the view level — filters querysets rather than
    rejecting individual object access (more efficient).
    """

    message = "This account is private. Follow to see their content."

    def has_object_permission(self, request, view, obj):
        # The 'obj' here is the user whose content is being accessed
        target_user = getattr(obj, "author", obj)

        # Public accounts are visible to everyone
        if not target_user.is_private:
            return True

        # Owner can always see own content
        if request.user == target_user:
            return True

        # Check if requesting user is an accepted follower
        if not request.user.is_authenticated:
            return False

        from apps.follows.models import Follow

        return Follow.objects.filter(
            follower=request.user,
            following=target_user,
            status="accepted",
        ).exists()


class IsNotBlocked(BasePermission):
    """
    Blocked users cannot interact with each other.

    WHY: Blocking must be enforced at the API level to prevent
    blocked users from liking, commenting, or viewing content
    from someone who blocked them.
    """

    message = "You cannot interact with this user."

    def has_object_permission(self, request, view, obj):
        if not request.user.is_authenticated:
            return True

        target_user = getattr(obj, "author", None) or getattr(obj, "user", None)
        if target_user is None or target_user == request.user:
            return True

        from apps.users.models import Block

        # Check both directions — if either user blocked the other
        return not Block.objects.filter(
            blocker=request.user, blocked=target_user
        ).exists() and not Block.objects.filter(
            blocker=target_user, blocked=request.user
        ).exists()


class IsAccountOwner(BasePermission):
    """
    Only the account owner can access this view.
    Used for profile updates, account deletion, etc.
    """

    def has_object_permission(self, request, view, obj):
        return obj == request.user

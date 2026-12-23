"""
User views — authentication endpoints and profile management.

WHY separate auth views from profile views:
- Auth views (register, login, logout) are public and use different
  permission/throttle classes than profile views.
- Profile views require authentication and use object-level permissions.
- Separation keeps each file focused and testable.
"""

from django.contrib.auth import get_user_model
from django.utils import timezone
from rest_framework import generics, status, viewsets
from rest_framework.decorators import action
from rest_framework.parsers import MultiPartParser
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework_simplejwt.tokens import RefreshToken
from rest_framework_simplejwt.views import TokenRefreshView
from drf_spectacular.utils import extend_schema, OpenApiExample

from common.exceptions import ResourceNotFound, ValidationFailed
from common.pagination import StandardPagination
from common.permissions import IsAccountOwner, IsOwnerOrReadOnly
from common.throttling import LoginThrottle
from common.utils import generate_signed_token, verify_signed_token

from .serializers import (
    ChangePasswordSerializer,
    CustomTokenObtainPairSerializer,
    EmailVerifySerializer,
    PasswordResetConfirmSerializer,
    PasswordResetRequestSerializer,
    UserAvatarSerializer,
    UserMinimalSerializer,
    UserPrivateSerializer,
    UserPublicSerializer,
    UserRegistrationSerializer,
    UserUpdateSerializer,
)

User = get_user_model()


# ═══════════════════════════════════════════════════════
# AUTHENTICATION VIEWS
# ═══════════════════════════════════════════════════════


class RegisterView(generics.CreateAPIView):
    """
    Register a new user account.

    Creates a user, sends a verification email via Celery,
    and returns JWT tokens so the user is immediately logged in.
    """

    serializer_class = UserRegistrationSerializer
    permission_classes = [AllowAny]

    @extend_schema(
        summary="Register a new user",
        description="Creates a new user account and returns JWT tokens.",
        tags=["Auth"],
        responses={201: UserPublicSerializer},
        examples=[
            OpenApiExample(
                "Registration",
                value={
                    "email": "user@example.com",
                    "username": "johndoe",
                    "display_name": "John Doe",
                    "password": "securepass123",
                    "password_confirm": "securepass123",
                },
                request_only=True,
            )
        ],
    )
    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = serializer.save()

        # Generate JWT tokens for immediate login after registration
        refresh = RefreshToken.for_user(user)

        # Trigger async email verification task
        from apps.users.tasks import send_verification_email

        send_verification_email.delay(str(user.id))

        return Response(
            {
                "user": UserPublicSerializer(user, context={"request": request}).data,
                "tokens": {
                    "access": str(refresh.access_token),
                    "refresh": str(refresh),
                },
            },
            status=status.HTTP_201_CREATED,
        )


class LoginView(generics.GenericAPIView):
    """
    Authenticate with email + password, receive JWT tokens.

    Rate limited to 5 attempts per 15 minutes to prevent brute-force.
    """

    serializer_class = CustomTokenObtainPairSerializer
    permission_classes = [AllowAny]
    throttle_classes = [LoginThrottle]

    @extend_schema(
        summary="Login with email and password",
        description="Returns JWT access and refresh tokens.",
        tags=["Auth"],
    )
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        return Response(serializer.validated_data, status=status.HTTP_200_OK)


class CustomTokenRefreshView(TokenRefreshView):
    """
    Refresh JWT access token using refresh token.

    WHY token rotation: Each refresh token can only be used ONCE.
    After use, a new refresh token is issued and the old one is
    blacklisted. This limits the damage if a refresh token is stolen.
    """

    @extend_schema(summary="Refresh access token", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        return super().post(request, *args, **kwargs)


class LogoutView(generics.GenericAPIView):
    """
    Logout by blacklisting the refresh token.

    WHY blacklist: JWT is stateless — you can't truly "invalidate"
    an access token. But we CAN blacklist the refresh token, so the
    user can't get new access tokens. The existing access token
    expires naturally after its 15-minute TTL.
    """

    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Logout (blacklist refresh token)", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        try:
            refresh_token = request.data.get("refresh")
            if not refresh_token:
                return Response(
                    {"detail": "Refresh token is required."},
                    status=status.HTTP_400_BAD_REQUEST,
                )
            token = RefreshToken(refresh_token)
            token.blacklist()
            return Response(
                {"detail": "Successfully logged out."},
                status=status.HTTP_200_OK,
            )
        except Exception:
            return Response(
                {"detail": "Invalid or expired token."},
                status=status.HTTP_400_BAD_REQUEST,
            )


class ChangePasswordView(generics.GenericAPIView):
    """Change password for the authenticated user."""

    serializer_class = ChangePasswordSerializer
    permission_classes = [IsAuthenticated]

    @extend_schema(summary="Change password", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        request.user.set_password(serializer.validated_data["new_password"])
        request.user.save(update_fields=["password"])

        return Response(
            {"detail": "Password changed successfully."},
            status=status.HTTP_200_OK,
        )


class PasswordResetRequestView(generics.GenericAPIView):
    """
    Request a password reset email.

    WHY always return 200: To prevent email enumeration attacks.
    Attackers should NOT be able to determine if an email is registered.
    """

    serializer_class = PasswordResetRequestSerializer
    permission_classes = [AllowAny]

    @extend_schema(summary="Request password reset email", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        email = serializer.validated_data["email"]
        try:
            user = User.objects.get(email=email)
            # Generate a time-limited token (24 hours)
            token = generate_signed_token({"user_id": str(user.id), "purpose": "password_reset"})

            # Send password reset email via Celery
            from apps.users.tasks import send_password_reset_email

            send_password_reset_email.delay(str(user.id), token)
        except User.DoesNotExist:
            pass  # Silently ignore — don't reveal if email exists

        return Response(
            {"detail": "If an account with that email exists, a reset link has been sent."},
            status=status.HTTP_200_OK,
        )


class PasswordResetConfirmView(generics.GenericAPIView):
    """Confirm password reset with signed token."""

    serializer_class = PasswordResetConfirmSerializer
    permission_classes = [AllowAny]

    @extend_schema(summary="Confirm password reset", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token_data = verify_signed_token(
            serializer.validated_data["token"],
            max_age=86400,  # 24 hours
        )

        if not token_data or token_data.get("purpose") != "password_reset":
            raise ValidationFailed("Invalid or expired reset token.")

        try:
            user = User.objects.get(id=token_data["user_id"])
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

        user.set_password(serializer.validated_data["new_password"])
        user.save(update_fields=["password"])

        return Response(
            {"detail": "Password reset successfully."},
            status=status.HTTP_200_OK,
        )


class EmailVerifyView(generics.GenericAPIView):
    """
    Verify user's email address using signed token.

    Uses Django's signing framework (signing.dumps/loads)
    for a secure, time-limited token.
    """

    serializer_class = EmailVerifySerializer
    permission_classes = [AllowAny]

    @extend_schema(summary="Verify email address", tags=["Auth"])
    def post(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)

        token_data = verify_signed_token(
            serializer.validated_data["token"],
            max_age=86400,  # 24 hours
        )

        if not token_data or token_data.get("purpose") != "email_verification":
            raise ValidationFailed("Invalid or expired verification token.")

        try:
            user = User.objects.get(id=token_data["user_id"])
        except User.DoesNotExist:
            raise ResourceNotFound("User not found.")

        user.is_email_verified = True
        user.save(update_fields=["is_email_verified"])

        return Response(
            {"detail": "Email verified successfully."},
            status=status.HTTP_200_OK,
        )


# ═══════════════════════════════════════════════════════
# USER PROFILE VIEWS
# ═══════════════════════════════════════════════════════


class UserViewSet(viewsets.ModelViewSet):
    """
    User profile management.

    Uses username as the lookup field (not UUID) for human-readable URLs.
    Different serializers are used based on whether the requesting user
    is viewing their own profile or someone else's.
    """

    queryset = User.objects.filter(is_active=True)
    lookup_field = "username"
    pagination_class = StandardPagination

    def get_serializer_class(self):
        """
        WHY dynamic serializer selection:
        - Listing users: show minimal public info
        - Viewing own profile: show full private info
        - Viewing other profiles: show public info only
        - Updating: use the update serializer
        """
        if self.action == "list":
            return UserPublicSerializer
        if self.action in ("update", "partial_update"):
            return UserUpdateSerializer
        if self.action == "retrieve":
            # Show private serializer only for own profile
            if self.kwargs.get("username") == getattr(self.request.user, "username", None):
                return UserPrivateSerializer
            return UserPublicSerializer
        return UserPublicSerializer

    def get_permissions(self):
        if self.action in ("list", "retrieve"):
            return [AllowAny()]
        if self.action in ("update", "partial_update", "destroy", "upload_avatar"):
            return [IsAuthenticated(), IsAccountOwner()]
        return [IsAuthenticated()]

    @extend_schema(summary="List users", tags=["Users"])
    def list(self, request, *args, **kwargs):
        return super().list(request, *args, **kwargs)

    @extend_schema(summary="Get user profile", tags=["Users"])
    def retrieve(self, request, *args, **kwargs):
        return super().retrieve(request, *args, **kwargs)

    @extend_schema(summary="Update user profile", tags=["Users"])
    def update(self, request, *args, **kwargs):
        return super().update(request, *args, **kwargs)

    @extend_schema(summary="Partial update user profile", tags=["Users"])
    def partial_update(self, request, *args, **kwargs):
        return super().partial_update(request, *args, **kwargs)

    @extend_schema(summary="Deactivate account (soft delete)", tags=["Users"])
    def destroy(self, request, *args, **kwargs):
        """
        Soft delete: deactivate the account instead of deleting data.

        WHY soft delete: Users may want to reactivate later.
        Also preserves data integrity for posts, comments, etc.
        """
        user = self.get_object()
        user.is_active = False
        user.save(update_fields=["is_active"])
        return Response(
            {"detail": "Account deactivated successfully."},
            status=status.HTTP_200_OK,
        )

    @extend_schema(
        summary="Upload avatar",
        description="Upload a profile picture. Accepts multipart/form-data.",
        tags=["Users"],
    )
    @action(
        detail=True,
        methods=["post"],
        url_path="avatar",
        parser_classes=[MultiPartParser],
        serializer_class=UserAvatarSerializer,
    )
    def upload_avatar(self, request, username=None):
        """Handle avatar upload as multipart/form-data."""
        user = self.get_object()
        serializer = UserAvatarSerializer(user, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()

        return Response(
            UserPublicSerializer(user, context={"request": request}).data,
            status=status.HTTP_200_OK,
        )

    # Search functionality
    search_fields = ["username", "display_name"]
    filterset_fields = ["is_verified", "is_private"]
    ordering_fields = ["created_at", "username"]
    ordering = ["-created_at"]

from django.contrib.auth import get_user_model
from django.db import transaction
from drf_spectacular.utils import extend_schema
from rest_framework import status
from rest_framework.filters import SearchFilter
from rest_framework.generics import (
    CreateAPIView,
    GenericAPIView,
    ListAPIView,
    RetrieveAPIView,
    RetrieveUpdateDestroyAPIView,
)
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework_simplejwt.views import (
    TokenBlacklistView,
    TokenObtainPairView,
    TokenRefreshView,
)

from common.pagination import RankedPagination

from .serializers import (
    ChangePasswordSerializer,
    MeSerializer,
    ProfileSerializer,
    RegisterSerializer,
    RequestPasswordResetSerializer,
    ResetPasswordSerializer,
    VerifyEmailSerializer,
)
from .tasks import send_password_reset_email, send_verification_email
from .tokens import revoke_sessions

User = get_user_model()


def run_after_commit(task, user):
    """Queue an email. If the queue is down, the error is logged and the request still succeeds."""
    transaction.on_commit(lambda: task.delay(str(user.pk)), robust=True)


@transaction.atomic
def set_password(user, password):
    user.set_password(password)
    user.save(update_fields=["password"])
    revoke_sessions(user)


@extend_schema(tags=["Auth"], summary="Create an account")
class RegisterView(CreateAPIView):
    serializer_class = RegisterSerializer
    permission_classes = [AllowAny]
    throttle_scope = "credentials"

    def perform_create(self, serializer):
        run_after_commit(send_verification_email, serializer.save())


@extend_schema(tags=["Auth"], summary="Log in with email and password")
class LoginView(TokenObtainPairView):
    throttle_scope = "credentials"


@extend_schema(tags=["Auth"], summary="Swap a refresh token for a new pair")
class RefreshView(TokenRefreshView):
    pass


@extend_schema(tags=["Auth"], summary="Log out by revoking a refresh token")
class LogoutView(TokenBlacklistView):
    pass


class ActionView(GenericAPIView):
    """Validates a body, does one thing, and answers with no content."""

    def post(self, request):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        self.perform(serializer.validated_data)
        return Response(status=status.HTTP_204_NO_CONTENT)


@extend_schema(tags=["Auth"], summary="Change password", responses={204: None})
class ChangePasswordView(ActionView):
    serializer_class = ChangePasswordSerializer
    throttle_scope = "credentials"

    def perform(self, data):
        set_password(self.request.user, data["new_password"])


@extend_schema(
    tags=["Auth"],
    summary="Ask for a password reset email",
    description="The answer is the same whether or not the email belongs to an account.",
    responses={204: None},
)
class RequestPasswordResetView(ActionView):
    serializer_class = RequestPasswordResetSerializer
    permission_classes = [AllowAny]
    throttle_scope = "credentials"

    def perform(self, data):
        user = User.objects.filter(email=data["email"], is_active=True).first()
        if user:
            run_after_commit(send_password_reset_email, user)


@extend_schema(tags=["Auth"], summary="Set a new password", responses={204: None})
class ResetPasswordView(ActionView):
    serializer_class = ResetPasswordSerializer
    permission_classes = [AllowAny]
    throttle_scope = "credentials"

    def perform(self, data):
        set_password(data["user"], data["new_password"])


@extend_schema(tags=["Auth"], summary="Confirm an email address", responses={204: None})
class VerifyEmailView(ActionView):
    serializer_class = VerifyEmailSerializer
    permission_classes = [AllowAny]

    def perform(self, data):
        data["user"].email_verified = True
        data["user"].save(update_fields=["email_verified"])


@extend_schema(tags=["Users"])
class MeView(RetrieveUpdateDestroyAPIView):
    """Your own account. DELETE deactivates it: the profile and posts disappear for everyone."""

    http_method_names = ["get", "patch", "delete", "head", "options"]
    serializer_class = MeSerializer

    def get_object(self):
        return self.request.user

    @transaction.atomic
    def perform_destroy(self, user):
        user.is_active = False
        user.save(update_fields=["is_active"])
        revoke_sessions(user)


@extend_schema(tags=["Users"], summary="Find people by username or display name")
class UserListView(ListAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [AllowAny]
    pagination_class = RankedPagination
    filter_backends = [SearchFilter]
    search_fields = ["username", "display_name"]
    queryset = User.objects.all()

    def get_queryset(self):
        viewer = self.request.user
        return (
            User.objects.visible_to(viewer)
            .with_relationship_to(viewer)
            .order_by("-followers_count", "username")
        )


@extend_schema(tags=["Users"], summary="Get a profile")
class ProfileView(RetrieveAPIView):
    serializer_class = ProfileSerializer
    permission_classes = [AllowAny]
    lookup_field = "username"
    queryset = User.objects.all()

    def get_queryset(self):
        viewer = self.request.user
        return User.objects.visible_to(viewer).with_relationship_to(viewer)

from django.urls import path

from apps.users import views

urlpatterns = [
    path("register/", views.RegisterView.as_view(), name="register"),
    path("login/", views.LoginView.as_view(), name="login"),
    path("refresh/", views.RefreshView.as_view(), name="refresh"),
    path("logout/", views.LogoutView.as_view(), name="logout"),
    path("password/", views.ChangePasswordView.as_view(), name="password-change"),
    path("password/reset/", views.RequestPasswordResetView.as_view(), name="password-reset"),
    path(
        "password/reset/confirm/", views.ResetPasswordView.as_view(), name="password-reset-confirm"
    ),
    path("email/verify/", views.VerifyEmailView.as_view(), name="email-verify"),
]

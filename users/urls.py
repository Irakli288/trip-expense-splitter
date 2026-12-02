from django.contrib.auth import views as auth_views
from django.urls import path, reverse_lazy

from . import views
from .forms import (
    LoginForm,
    StyledPasswordChangeForm,
    StyledPasswordResetForm,
    StyledSetPasswordForm,
)

app_name = "users"

urlpatterns = [
    # Вход и выход: представления Django, свои только шаблоны и форма.
    path(
        "login/",
        auth_views.LoginView.as_view(
            template_name="registration/login.html",
            form_class=LoginForm,
            extra_context={"title": "Вход"},
        ),
        name="login",
    ),
    # Выход в Django 5 работает только по POST (кнопка в меню).
    path("logout/", auth_views.LogoutView.as_view(), name="logout"),
    path("register/", views.RegisterView.as_view(), name="register"),
    path(
        "register/done/",
        views.RegisterDoneView.as_view(),
        name="register_done",
    ),
    path("profile/", views.ProfileUpdateView.as_view(), name="profile"),
    # Смена пароля: нужен вход и старый пароль.
    path(
        "password-change/",
        auth_views.PasswordChangeView.as_view(
            template_name="registration/password_change_form.html",
            form_class=StyledPasswordChangeForm,
            success_url=reverse_lazy("users:password_change_done"),
            extra_context={"title": "Смена пароля"},
        ),
        name="password_change",
    ),
    path(
        "password-change/done/",
        auth_views.PasswordChangeDoneView.as_view(
            template_name="registration/password_change_done.html",
            extra_context={"title": "Пароль изменен"},
        ),
        name="password_change_done",
    ),
    # Восстановление пароля: письмо со ссылкой на почту.
    path(
        "password-reset/",
        auth_views.PasswordResetView.as_view(
            template_name="registration/password_reset_form.html",
            form_class=StyledPasswordResetForm,
            email_template_name="registration/password_reset_email.html",
            subject_template_name="registration/password_reset_subject.txt",
            success_url=reverse_lazy("users:password_reset_done"),
            extra_context={"title": "Восстановление пароля"},
        ),
        name="password_reset",
    ),
    path(
        "password-reset/done/",
        auth_views.PasswordResetDoneView.as_view(
            template_name="registration/password_reset_done.html",
            extra_context={"title": "Письмо отправлено"},
        ),
        name="password_reset_done",
    ),
    path(
        "password-reset/<uidb64>/<token>/",
        auth_views.PasswordResetConfirmView.as_view(
            template_name="registration/password_reset_confirm.html",
            form_class=StyledSetPasswordForm,
            success_url=reverse_lazy("users:password_reset_complete"),
            extra_context={"title": "Новый пароль"},
        ),
        name="password_reset_confirm",
    ),
    path(
        "password-reset/complete/",
        auth_views.PasswordResetCompleteView.as_view(
            template_name="registration/password_reset_complete.html",
            extra_context={"title": "Пароль восстановлен"},
        ),
        name="password_reset_complete",
    ),
]

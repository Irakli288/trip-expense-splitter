"""Маршруты приложения users."""

import pytest
from django.contrib.auth import views as auth_views
from django.urls import resolve, reverse

from users import views


@pytest.mark.parametrize(
    ("name", "url"),
    [
        ("users:login", "/users/login/"),
        ("users:logout", "/users/logout/"),
        ("users:register", "/users/register/"),
        ("users:register_done", "/users/register/done/"),
        ("users:profile", "/users/profile/"),
        ("users:password_change", "/users/password-change/"),
        ("users:password_reset", "/users/password-reset/"),
    ],
)
def test_reverse_gives_url(name, url):
    assert reverse(name) == url


@pytest.mark.parametrize(
    ("url", "view_class"),
    [
        ("/users/login/", views.UserLoginView),
        ("/users/logout/", auth_views.LogoutView),
        ("/users/register/", views.RegisterView),
        ("/users/profile/", views.ProfileUpdateView),
        ("/users/password-change/", auth_views.PasswordChangeView),
    ],
)
def test_url_resolves_to_view(url, view_class):
    assert resolve(url).func.view_class is view_class


def test_password_reset_confirm_url():
    url = reverse(
        "users:password_reset_confirm",
        kwargs={"uidb64": "MQ", "token": "abc-123"},
    )
    assert url == "/users/password-reset/MQ/abc-123/"

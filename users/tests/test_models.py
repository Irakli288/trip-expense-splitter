"""Модель пользователя users.User."""

import pytest
from django.conf import settings
from django.contrib.auth import get_user_model

from db.testing import TEST_PASSWORD
from users.models import User


def test_custom_user_model_in_settings():
    assert settings.AUTH_USER_MODEL == "users.User"
    assert get_user_model() is User


def test_create_user(user):
    saved = User.objects.get(username="test_user")
    assert saved.email == "test_user@example.com"
    assert saved.name == "Тестовый пользователь"
    assert saved.is_active
    assert not saved.is_staff
    assert not saved.is_superuser


def test_password_is_hashed(user):
    """В базе хранится хеш, а не сам пароль."""
    assert user.password != TEST_PASSWORD
    assert user.password.startswith("pbkdf2_sha256$")
    assert user.check_password(TEST_PASSWORD)
    assert not user.check_password("wrong_password")


def test_set_password_changes_hash(user):
    old_hash = user.password
    user.set_password("new_password_456")
    user.save()
    user.refresh_from_db()
    assert user.password != old_hash
    assert user.check_password("new_password_456")


@pytest.mark.parametrize(
    ("name", "expected"),
    [("Анна Петрова", "Анна Петрова"), ("", "anna")],
)
def test_str_uses_name_or_login(db, name, expected):
    person = User.objects.create_user("anna", password=TEST_PASSWORD,
                                      name=name)
    assert str(person) == expected


def test_create_superuser(db):
    admin = User.objects.create_superuser(
        "admin", "admin@example.com", TEST_PASSWORD, name="Админ"
    )
    assert admin.is_staff and admin.is_superuser
    assert admin.has_perm("expenses.cancel_expense")


def test_manager_rights_come_from_group(manager, user):
    assert manager.has_perm("expenses.cancel_expense")
    assert not user.has_perm("expenses.cancel_expense")

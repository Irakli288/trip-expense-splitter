"""Формы регистрации, входа и профиля."""

import pytest

from db.testing import TEST_PASSWORD
from users.forms import CustomUserCreationForm, LoginForm, UserProfileForm

NEW_PASSWORD = "Strong-pass-2026"


def register_data(**overrides):
    data = {
        "username": "new_user",
        "name": "Новый пользователь",
        "email": "new_user@example.com",
        "password1": NEW_PASSWORD,
        "password2": NEW_PASSWORD,
    }
    data.update(overrides)
    return data


def test_registration_form_valid(db):
    form = CustomUserCreationForm(data=register_data())
    assert form.is_valid(), form.errors
    person = form.save()
    assert person.check_password(NEW_PASSWORD)
    assert person.password != NEW_PASSWORD


def test_registration_existing_username(user):
    form = CustomUserCreationForm(data=register_data(username=user.username))
    assert not form.is_valid()
    assert "username" in form.errors


def test_registration_existing_email_any_case(user):
    """Почта занята, даже если написать ее заглавными буквами."""
    form = CustomUserCreationForm(
        data=register_data(email="TEST_USER@example.com")
    )
    assert not form.is_valid()
    assert form.errors["email"] == [
        "Эта почта уже указана у другого пользователя."
    ]


def test_registration_email_saved_lowercase(db):
    form = CustomUserCreationForm(data=register_data(email="New@Example.COM"))
    assert form.is_valid()
    assert form.save().email == "new@example.com"


@pytest.mark.parametrize(
    ("overrides", "field"),
    [
        ({"password2": "Other-pass-2026"}, "password2"),
        ({"password1": "12345", "password2": "12345"}, "password2"),
        ({"name": "  123 "}, "name"),
        ({"email": "not-an-email"}, "email"),
        ({"username": ""}, "username"),
    ],
    ids=["passwords-differ", "weak-password", "name-without-letters",
         "bad-email", "empty-username"],
)
def test_registration_errors(db, overrides, field):
    form = CustomUserCreationForm(data=register_data(**overrides))
    assert not form.is_valid()
    assert field in form.errors


def test_login_form(rf, user):
    request = rf.post("/users/login/")
    good = LoginForm(request, data={
        "username": "test_user", "password": TEST_PASSWORD,
    })
    assert good.is_valid()
    assert good.get_user() == user
    bad = LoginForm(request, data={
        "username": "test_user", "password": "wrong",
    })
    assert not bad.is_valid()
    assert "Неверное имя пользователя или пароль." in bad.non_field_errors()


def test_profile_form_fields(user):
    """В профиле меняются только имя и почта, логина в форме нет."""
    form = UserProfileForm(instance=user)
    assert list(form.fields) == ["name", "email"]
    assert form.fields["email"].required


def test_profile_form_email_of_other_user(user, another_user):
    form = UserProfileForm(
        data={"name": "Тест", "email": another_user.email}, instance=user
    )
    assert not form.is_valid()
    assert "email" in form.errors


def test_profile_form_keeps_own_email(user):
    form = UserProfileForm(
        data={"name": "Новое имя", "email": user.email}, instance=user
    )
    assert form.is_valid(), form.errors

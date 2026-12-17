"""Регистрация, вход, выход и профиль через HTTP-запросы."""

from django.contrib.auth import get_user, get_user_model
from django.urls import reverse

from db.testing import TEST_PASSWORD

User = get_user_model()

LOGIN_URL = reverse("users:login")
LOGOUT_URL = reverse("users:logout")
PROFILE_URL = reverse("users:profile")
REGISTER_URL = reverse("users:register")


def test_register_page(client, db):
    response = client.get(REGISTER_URL)
    assert response.status_code == 200
    assert response.context["title"] == "Регистрация"


def test_register_creates_user(client, db):
    response = client.post(REGISTER_URL, {
        "username": "new_user",
        "name": "Новый пользователь",
        "email": "new_user@example.com",
        "password1": "Strong-pass-2026",
        "password2": "Strong-pass-2026",
    })
    assert response.status_code == 302
    assert response.url == reverse("users:register_done")
    person = User.objects.get(username="new_user")
    assert person.check_password("Strong-pass-2026")


def test_register_with_errors(client, user):
    response = client.post(REGISTER_URL, {
        "username": user.username, "name": "Копия", "email": "x@example.com",
        "password1": "Strong-pass-2026", "password2": "Strong-pass-2026",
    })
    assert response.status_code == 200
    assert "username" in response.context["form"].errors
    assert User.objects.count() == 1


def test_login_success(client, user):
    response = client.post(LOGIN_URL, {
        "username": "test_user", "password": TEST_PASSWORD,
    })
    assert response.status_code == 302
    assert response.url == reverse("homepage:index")
    assert get_user(client) == user


def test_login_wrong_password(client, user):
    response = client.post(LOGIN_URL, {
        "username": "test_user", "password": "wrong",
    })
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not get_user(client).is_authenticated


def test_login_returns_to_next(client, user):
    expenses_url = reverse("expenses:list")
    response = client.post(f"{LOGIN_URL}?next={expenses_url}", {
        "username": "test_user", "password": TEST_PASSWORD,
    })
    assert response.url == expenses_url


def test_logout_by_post(authenticated_client):
    response = authenticated_client.post(LOGOUT_URL)
    assert response.status_code == 302
    assert not get_user(authenticated_client).is_authenticated


def test_logout_by_get_not_allowed(authenticated_client, user):
    """В Django 5 выход только по POST: ссылка из письма не разлогинит."""
    response = authenticated_client.get(LOGOUT_URL)
    assert response.status_code == 405
    assert get_user(authenticated_client) == user


def test_profile_needs_login(client, db):
    response = client.get(PROFILE_URL)
    assert response.status_code == 302
    assert response.url == f"{LOGIN_URL}?next={PROFILE_URL}"


def test_profile_shows_own_data(authenticated_client, user):
    response = authenticated_client.get(PROFILE_URL)
    assert response.status_code == 200
    assert response.context["object"] == user
    assert user.username in response.content.decode()


def test_profile_update(authenticated_client, user):
    """Имя и почта меняются, логин — нет, даже если прислать его в POST."""
    response = authenticated_client.post(PROFILE_URL, {
        "name": "Новое имя",
        "email": "new_mail@example.com",
        "username": "hacker",
    })
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.name == "Новое имя"
    assert user.email == "new_mail@example.com"
    assert user.username == "test_user"


def test_profile_update_by_guest(client, user):
    """Гость не может изменить профиль: переход на вход, данных не меняем."""
    response = client.post(PROFILE_URL, {"name": "Взлом", "email": "x@x.ru"})
    assert response.status_code == 302
    assert response.url.startswith(LOGIN_URL)
    user.refresh_from_db()
    assert user.name == "Тестовый пользователь"


def test_password_change(authenticated_client, user):
    response = authenticated_client.post(reverse("users:password_change"), {
        "old_password": TEST_PASSWORD,
        "new_password1": "Another-pass-2026",
        "new_password2": "Another-pass-2026",
    })
    assert response.status_code == 302
    user.refresh_from_db()
    assert user.check_password("Another-pass-2026")
    # Сессия после смены пароля сохраняется.
    assert get_user(authenticated_client) == user

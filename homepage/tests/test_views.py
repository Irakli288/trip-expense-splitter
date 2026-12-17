"""Главная страница: открывается, показывает итоги по сервису."""

from decimal import Decimal

from django.urls import reverse

INDEX_URL = reverse("homepage:index")


def test_homepage_opens(client, db):
    """Главная доступна гостю.

    Фикстура db нужна, хотя тест не создает записей: страница
    считает поездки и расходы, то есть обращается к базе.
    """
    response = client.get("/")
    assert response.status_code == 200


def test_homepage_uses_template_and_title(client, db):
    response = client.get(INDEX_URL)
    assert "homepage/index.html" in [t.name for t in response.templates]
    assert response.context["title"] == "Главная"


def test_homepage_for_empty_database(client, db):
    """Без поездок и расходов итоги нулевые, страница не падает."""
    summary = client.get(INDEX_URL).context["summary"]
    assert summary["trips_count"] == 0
    assert summary["expenses_count"] == 0
    assert summary["expenses_total"] == Decimal("0")
    assert summary["max_amount"] is None


def test_homepage_summary_skips_cancelled(client, expense, cancelled_expense):
    """Отмененный расход не входит в сумму, но считается отдельно."""
    summary = client.get(INDEX_URL).context["summary"]
    assert summary["trips_count"] == 1
    assert summary["participants_count"] == 3
    assert summary["expenses_count"] == 1
    assert summary["expenses_total"] == expense.amount
    assert summary["cancelled_count"] == 1


def test_menu_for_guest_and_user(client, user):
    """Гостю меню предлагает вход, вошедшему — профиль и выход."""
    guest_page = client.get(INDEX_URL).content.decode()
    assert reverse("users:login") in guest_page
    assert reverse("users:logout") not in guest_page

    client.force_login(user)
    user_page = client.get(INDEX_URL).content.decode()
    assert reverse("users:profile") in user_page
    assert reverse("users:logout") in user_page
    assert user.name in user_page

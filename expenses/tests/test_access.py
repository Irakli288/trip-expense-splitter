"""Разграничение доступа к расходам.

Обычный пользователь видит, меняет и отменяет только свои расходы.
Чужой расход для него как несуществующий: ответ 404, данные
не раскрываются и не меняются. Гостя отправляем на страницу входа.
Менеджер (группа с правами) работает со всеми расходами.
"""

import pytest
from django.urls import reverse

from expenses.models import Expense, Status

LOGIN_URL = reverse("users:login")


def protected_urls(item):
    return {
        "list": reverse("expenses:list"),
        "create": reverse("expenses:create"),
        "detail": reverse("expenses:detail", args=[item.pk]),
        "update": reverse("expenses:update", args=[item.pk]),
    }


# ---------- Гость ----------

@pytest.mark.parametrize("page", ["list", "create", "detail", "update"])
def test_guest_redirected_to_login(client, expense, page):
    url = protected_urls(expense)[page]
    response = client.get(url)
    assert response.status_code == 302
    assert response.url == f"{LOGIN_URL}?next={url}"


def test_guest_cannot_cancel(client, expense):
    url = reverse("expenses:cancel", args=[expense.pk])
    response = client.post(url)
    assert response.status_code == 302
    assert response.url.startswith(LOGIN_URL)
    expense.refresh_from_db()
    assert expense.status == Status.ACTIVE


@pytest.mark.parametrize(
    "url_name",
    ["homepage:index", "trips:list", "expenses:statistics"],
)
def test_public_pages_open_for_guest(client, db, url_name):
    assert client.get(reverse(url_name)).status_code == 200


# ---------- Чужие расходы ----------

def test_list_shows_only_own(authenticated_client, expense, another_expense):
    expenses = list(authenticated_client.get(
        reverse("expenses:list")
    ).context["expenses"])
    assert expenses == [expense]


def test_second_user_sees_own_expense(another_client, expense,
                                      another_expense):
    """Общие фикстуры: второй пользователь и его расход."""
    expenses = list(another_client.get(
        reverse("expenses:list")
    ).context["expenses"])
    assert expenses == [another_expense]


def test_own_detail_200_foreign_404(authenticated_client, expense,
                                    another_expense):
    own = authenticated_client.get(expense.get_absolute_url())
    foreign = authenticated_client.get(another_expense.get_absolute_url())
    assert own.status_code == 200
    assert foreign.status_code == 404
    assert another_expense.title not in foreign.content.decode()


def test_foreign_expense_edit_forbidden(authenticated_client,
                                        another_expense, expense_data):
    url = reverse("expenses:update", args=[another_expense.pk])
    assert authenticated_client.get(url).status_code == 404
    response = authenticated_client.post(url, expense_data(title="Взлом"))
    assert response.status_code == 404
    another_expense.refresh_from_db()
    assert another_expense.title == "Ужин в ресторане"


def test_foreign_expense_cancel_forbidden(authenticated_client,
                                          another_expense):
    url = reverse("expenses:cancel", args=[another_expense.pk])
    assert authenticated_client.post(url).status_code == 404
    another_expense.refresh_from_db()
    assert another_expense.status == Status.ACTIVE


def test_foreign_trip_filter_adds_nothing(authenticated_client, expense,
                                          another_expense):
    """Параметр поездки в адресе не добавляет чужие расходы."""
    response = authenticated_client.get(
        reverse("expenses:list"), {"q": "ужин"}
    )
    assert list(response.context["expenses"]) == []


def test_buttons_only_on_own_expense(authenticated_client, expense,
                                     another_expense, trip):
    """На странице поездки ссылка есть только у своего расхода."""
    page = authenticated_client.get(trip.get_absolute_url()).content.decode()
    assert expense.get_absolute_url() in page
    assert another_expense.get_absolute_url() not in page
    # Название чужого расхода видно: поездка общая.
    assert another_expense.title in page


def test_statistics_links_only_to_allowed(authenticated_client, expense,
                                          another_expense):
    """Статистика не дает ссылок на расходы, которые откроются с 404."""
    page = authenticated_client.get(
        reverse("expenses:statistics")
    ).content.decode()
    assert expense.get_absolute_url() in page
    assert another_expense.get_absolute_url() not in page


def test_statistics_links_for_guest(client, expense):
    page = client.get(reverse("expenses:statistics")).content.decode()
    assert expense.title in page
    assert expense.get_absolute_url() not in page


# ---------- Менеджер ----------

def test_manager_sees_all(manager_client, expense, another_expense):
    expenses = set(manager_client.get(
        reverse("expenses:list")
    ).context["expenses"])
    assert expenses == {expense, another_expense}
    url = another_expense.get_absolute_url()
    assert manager_client.get(url).status_code == 200


def test_manager_cancels_foreign_expense(manager_client, another_expense):
    url = reverse("expenses:cancel", args=[another_expense.pk])
    assert manager_client.post(url).status_code == 302
    another_expense.refresh_from_db()
    assert another_expense.status == Status.CANCELLED
    # Автор не меняется: отменил менеджер, но расход по-прежнему чужой.
    assert another_expense.owner.username == "another_user"
    assert Expense.objects.count() == 1

"""Страницы расходов для вошедшего пользователя.

Список, карточка, добавление, редактирование и отмена расхода.
Запросы идут через тестовый клиент Django: страница получает
настоящий HTTP-запрос и проходит все middleware.
"""

from datetime import date
from decimal import Decimal

from django.contrib.messages import get_messages
from django.urls import reverse

from db.testing import make_expense
from expenses.models import Expense, Status

LIST_URL = reverse("expenses:list")
CREATE_URL = reverse("expenses:create")


def cancel_url(item):
    return reverse("expenses:cancel", args=[item.pk])


# ---------- Список ----------

def test_list_opens_with_own_expenses(authenticated_client, expense):
    response = authenticated_client.get(LIST_URL)
    assert response.status_code == 200
    assert "expenses/expense_list.html" in [
        t.name for t in response.templates
    ]
    assert list(response.context["expenses"]) == [expense]


def test_list_counts_and_total(authenticated_client, user, trip,
                               participants, another_expense):
    """Два своих расхода и один чужой: в списке только свои."""
    first = make_expense(user, trip, participants, title="Обед")
    second = make_expense(
        user, trip, participants, title="Музей", status=Status.CANCELLED
    )
    response = authenticated_client.get(LIST_URL)
    expenses = list(response.context["expenses"])
    assert len(expenses) == 2
    assert set(expenses) == {first, second}
    assert another_expense not in expenses
    summary = response.context["summary"]
    assert summary["expenses_count"] == 2
    assert summary["cancelled_count"] == 1
    # Отмененный расход в сумму не входит.
    assert summary["expenses_total"] == first.amount


def test_list_filters(authenticated_client, user, trip, participants):
    make_expense(user, trip, participants, title="Обед", category="еда")
    make_expense(user, trip, participants, title="Поезд",
                 amount=Decimal("9000"))
    response = authenticated_client.get(
        LIST_URL, {"category": "еда", "q": "обед"}
    )
    assert [item.title for item in response.context["expenses"]] == ["Обед"]
    response = authenticated_client.get(LIST_URL, {"min_amount": "5000"})
    assert [item.title for item in response.context["expenses"]] == ["Поезд"]


def test_list_bad_filter_shows_warning(authenticated_client, expense):
    response = authenticated_client.get(LIST_URL, {"min_amount": "abc"})
    assert response.status_code == 200
    assert response.context["filter_error"]
    # С ошибкой в фильтре показываем весь список, а не пустой.
    assert list(response.context["expenses"]) == [expense]


# ---------- Карточка ----------

def test_detail_of_own_expense(authenticated_client, expense):
    response = authenticated_client.get(expense.get_absolute_url())
    assert response.status_code == 200
    assert response.context["expense"] == expense
    assert response.context["title"] == "Расход «Билеты на поезд»"
    assert response.context["share"] == 1000
    page = response.content.decode()
    # Связанные данные: поездка (со ссылкой), плательщик, участники.
    assert expense.trip.name in page
    assert expense.trip.get_absolute_url() in page
    assert "Анна" in page and "Вера" in page


def test_detail_of_missing_expense(authenticated_client, db):
    url = reverse("expenses:detail", args=[999])
    assert authenticated_client.get(url).status_code == 404


# ---------- Добавление ----------

def test_create_page(authenticated_client, trip):
    response = authenticated_client.get(CREATE_URL, {"trip": trip.pk})
    assert response.status_code == 200
    assert response.context["form"].fields["trip"].initial == trip


def test_create_with_unknown_trip(authenticated_client, db):
    response = authenticated_client.get(CREATE_URL, {"trip": 999})
    assert response.status_code == 404


def test_create_expense(authenticated_client, user, expense_data,
                        another_user):
    """Автор — вошедший пользователь, даже если в POST подставить другого."""
    data = expense_data(owner=another_user.pk)
    response = authenticated_client.post(CREATE_URL, data)
    created = Expense.objects.get()
    assert response.status_code == 302
    assert response.url == created.get_absolute_url()
    assert created.owner == user
    assert created.title == "Продукты"
    assert created.amount == Decimal("1200.50")
    assert created.split_between.count() == 3
    messages = [str(m) for m in get_messages(response.wsgi_request)]
    assert messages == ["Расход «Продукты» добавлен."]


def test_create_with_errors_saves_nothing(authenticated_client, expense_data):
    response = authenticated_client.post(
        CREATE_URL, expense_data(expense_date="2026-12-31")
    )
    assert response.status_code == 200
    assert response.context["form"].errors
    assert not Expense.objects.exists()


# ---------- Редактирование ----------

def test_edit_own_expense(authenticated_client, expense, user, expense_data):
    """Меняется тот же объект: новых записей нет, автор прежний."""
    url = reverse("expenses:update", args=[expense.pk])
    response = authenticated_client.post(url, expense_data(
        title="Билеты обратно", amount="3500", expense_date="2026-07-05",
    ))
    assert response.status_code == 302
    expense.refresh_from_db()
    assert expense.title == "Билеты обратно"
    assert expense.amount == Decimal("3500")
    assert expense.expense_date == date(2026, 7, 5)
    assert expense.owner == user
    assert Expense.objects.count() == 1


def test_edit_page_has_saved_values(authenticated_client, expense):
    url = reverse("expenses:update", args=[expense.pk])
    response = authenticated_client.get(url)
    assert response.status_code == 200
    assert response.context["form"].instance == expense
    assert response.context["form"]["title"].value() == expense.title


# ---------- Отмена ----------

def test_cancel_by_post(authenticated_client, expense):
    response = authenticated_client.post(cancel_url(expense))
    assert response.status_code == 302
    assert response.url == expense.get_absolute_url()
    expense.refresh_from_db()
    assert expense.status == Status.CANCELLED


def test_cancel_by_get_not_allowed(authenticated_client, expense):
    """GET не меняет данные: ответ 405, статус прежний."""
    response = authenticated_client.get(cancel_url(expense))
    assert response.status_code == 405
    expense.refresh_from_db()
    assert expense.status == Status.ACTIVE


def test_cancel_twice(authenticated_client, cancelled_expense):
    """Повторная отмена: расход не найден среди действующих — 404."""
    response = authenticated_client.post(cancel_url(cancelled_expense))
    assert response.status_code == 404
    cancelled_expense.refresh_from_db()
    assert cancelled_expense.status == Status.CANCELLED


def test_cancel_missing_expense(authenticated_client, db):
    url = reverse("expenses:cancel", args=[999])
    assert authenticated_client.post(url).status_code == 404

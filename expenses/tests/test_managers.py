"""Методы ExpenseQuerySet: выборки по статусу, поездке, правам."""

from decimal import Decimal

import pytest
from django.contrib.auth.models import AnonymousUser

from db.testing import make_expense
from expenses.models import Expense, Status


def test_active_and_cancelled(expense, cancelled_expense):
    """Каждый метод возвращает только записи своего статуса."""
    assert list(Expense.objects.active()) == [expense]
    assert list(Expense.objects.cancelled()) == [cancelled_expense]


@pytest.mark.parametrize(
    ("status", "expected_titles"),
    [
        (Status.ACTIVE, ["Обед", "Такси"]),
        (Status.CANCELLED, ["Музей"]),
    ],
)
def test_filter_by_status(user, trip, participants, status, expected_titles):
    """Для каждого статуса pytest запускает отдельную проверку."""
    make_expense(user, trip, participants, title="Обед")
    make_expense(user, trip, participants, title="Такси")
    make_expense(
        user, trip, participants, title="Музей", status=Status.CANCELLED
    )
    found = Expense.objects.filter(status=status).order_by("title")
    assert [item.title for item in found] == expected_titles
    method = {
        Status.ACTIVE: Expense.objects.active,
        Status.CANCELLED: Expense.objects.cancelled,
    }[status]
    assert sorted(item.title for item in method()) == expected_titles


def test_for_trip(user, expense, another_trip):
    """for_trip() оставляет расходы одной поездки."""
    people = list(another_trip.participants.all())
    other = make_expense(user, another_trip, people, title="Паром")
    assert list(Expense.objects.for_trip(expense.trip_id)) == [expense]
    assert list(Expense.objects.for_trip(another_trip.pk)) == [other]


def test_methods_can_be_chained(user, trip, participants, another_trip):
    make_expense(user, trip, participants, status=Status.CANCELLED)
    wanted = make_expense(user, trip, participants, title="Ужин")
    people = list(another_trip.participants.all())
    make_expense(user, another_trip, people, title="Ужин")
    assert list(Expense.objects.for_trip(trip.pk).active()) == [wanted]


@pytest.mark.parametrize(
    ("query", "found"),
    [
        ("билеты", True),    # часть названия, другой регистр
        ("анна", True),      # имя плательщика
        ("тестовая", True),  # название поездки
        ("самолет", False),
    ],
)
def test_search(expense, query, found):
    assert Expense.objects.search(query).exists() is found


def test_visible_to_owner_only(expense, another_expense, user, another_user):
    """Обычный пользователь видит только свои расходы."""
    assert list(Expense.objects.visible_to(user)) == [expense]
    assert list(Expense.objects.visible_to(another_user)) == [another_expense]


def test_editable_and_cancellable_by_owner(expense, another_expense, user):
    assert list(Expense.objects.editable_by(user)) == [expense]
    assert list(Expense.objects.cancellable_by(user)) == [expense]


def test_manager_sees_everything(expense, another_expense, manager):
    """Менеджер с правами из группы получает все расходы."""
    everything = {expense, another_expense}
    assert set(Expense.objects.visible_to(manager)) == everything
    assert set(Expense.objects.editable_by(manager)) == everything
    assert set(Expense.objects.cancellable_by(manager)) == everything


def test_guest_sees_nothing(expense):
    guest = AnonymousUser()
    assert not Expense.objects.visible_to(guest).exists()
    assert not Expense.objects.editable_by(guest).exists()
    assert not Expense.objects.cancellable_by(guest).exists()


def test_with_relations_single_query(expense, django_assert_num_queries):
    """Поездка, плательщик и автор приходят тем же запросом."""
    with django_assert_num_queries(1):
        item = Expense.objects.with_relations().get(pk=expense.pk)
        assert (item.trip.name, item.payer.name, item.owner.username) == (
            "Тестовая поездка", "Анна", "test_user",
        )


def test_large_amount_filter(user, trip, participants):
    make_expense(user, trip, participants, amount=Decimal("15000"))
    make_expense(user, trip, participants, amount=Decimal("500"))
    assert Expense.objects.filter(is_large=True).count() == 1

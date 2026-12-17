"""Метод with_totals() менеджера поездок."""

from decimal import Decimal

from db.testing import make_expense
from trips.models import Trip


def test_with_totals_counts_only_active(trip, expense, cancelled_expense):
    """Отмененный расход не входит ни в сумму, ни в количество."""
    row = Trip.objects.with_totals().get(pk=trip.pk)
    assert row.total == expense.amount
    assert row.expenses_count == 1
    assert row.participants_count == 3


def test_with_totals_for_empty_trip(another_trip):
    """Поездка без расходов: сумма 0, а не None."""
    row = Trip.objects.with_totals().get(pk=another_trip.pk)
    assert row.total == Decimal("0")
    assert row.expenses_count == 0
    assert row.participants_count == 1


def test_participants_do_not_multiply_total(user, trip, participants):
    """Сумма не умножается на число участников (подзапрос)."""
    make_expense(user, trip, participants, amount=Decimal("100"))
    make_expense(user, trip, participants, amount=Decimal("200"))
    row = Trip.objects.with_totals().get(pk=trip.pk)
    assert row.total == Decimal("300")
    assert row.expenses_count == 2


def test_get_total_uses_annotation(trip, expense, django_assert_num_queries):
    """Если сумма уже посчитана with_totals(), запроса не будет."""
    row = Trip.objects.with_totals().get(pk=trip.pk)
    with django_assert_num_queries(0):
        assert row.get_total() == expense.amount

"""Модель расхода: создание, связи, вычисляемые поля, отмена."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError

from db.testing import TRIP_START, make_expense
from expenses.models import Category, Expense, Status


def test_expense_creation(expense, user, trip, participants):
    """Расход сохраняется с переданными значениями и связями."""
    saved = Expense.objects.get(pk=expense.pk)
    assert saved.title == "Билеты на поезд"
    assert saved.amount == Decimal("3000.00")
    assert saved.category == Category.TRANSPORT
    assert saved.expense_date == TRIP_START
    assert saved.status == Status.ACTIVE
    # Связи «многие к одному»: автор, поездка, плательщик.
    assert saved.owner == user
    assert saved.trip == trip
    assert saved.payer == participants[0]
    # Связь «многие ко многим»: на кого делится расход.
    assert list(saved.split_between.order_by("pk")) == participants


def test_related_names(expense, user, trip, participants):
    """Обратные связи: расходы автора, поездки и плательщика."""
    assert list(user.expenses.all()) == [expense]
    assert list(trip.expenses.all()) == [expense]
    assert list(participants[0].paid_expenses.all()) == [expense]
    assert list(participants[2].shared_expenses.all()) == [expense]


def test_default_status_and_category(user, trip, participants):
    item = Expense.objects.create(
        owner=user, trip=trip, title="Сувениры", amount=Decimal("700"),
        expense_date=TRIP_START, payer=participants[0],
    )
    assert item.status == Status.ACTIVE
    assert item.category == Category.OTHER


def test_str_and_url(expense):
    assert str(expense) == "Билеты на поезд — 3000.00 ₽"
    assert expense.get_absolute_url() == f"/expenses/{expense.pk}/"


def test_share_rounds_up(user, trip, participants):
    """1000 ₽ на троих: доля округляется вверх до копеек."""
    item = make_expense(user, trip, participants, amount=Decimal("1000"))
    assert item.get_share() == pytest.approx(333.34)


@pytest.mark.parametrize(
    ("amount", "is_large"),
    [("9999.99", False), ("10000.00", True), ("25000.00", True)],
)
def test_is_large_counted_by_database(user, trip, participants, amount,
                                      is_large):
    """Признак крупного расхода считает база (GeneratedField)."""
    item = make_expense(user, trip, participants, amount=Decimal(amount))
    item.refresh_from_db()
    assert item.is_large is is_large


def test_cancel_changes_only_status(expense):
    expense.cancel()
    expense.refresh_from_db()
    assert expense.status == Status.CANCELLED
    assert expense.is_cancelled
    assert expense.amount == Decimal("3000.00")


def test_amount_must_be_positive(user, trip, participants):
    """Ограничение базы expense_amount_positive."""
    with pytest.raises(IntegrityError), transaction.atomic():
        make_expense(user, trip, participants, amount=Decimal("0"))


def test_unknown_category_rejected_by_database(user, trip, participants):
    with pytest.raises(IntegrityError), transaction.atomic():
        make_expense(user, trip, participants, category="казино")


def test_payer_must_be_from_same_trip(user, trip, another_trip):
    """clean() не дает выбрать плательщика из другой поездки."""
    item = Expense(
        owner=user, trip=trip, title="Такси", amount=Decimal("500"),
        expense_date=date(2026, 7, 2),
        payer=another_trip.participants.get(),
    )
    with pytest.raises(ValidationError) as error:
        item.full_clean()
    assert "payer" in error.value.message_dict


def test_user_with_expenses_cannot_be_deleted(expense, user):
    """PROTECT: расходы не должны остаться без автора."""
    with pytest.raises(ProtectedError):
        user.delete()

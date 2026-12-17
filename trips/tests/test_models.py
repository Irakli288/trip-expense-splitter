"""Модели поездки и участника: создание, связи, правила."""

from datetime import date
from decimal import Decimal

import pytest
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction

from db.testing import TRIP_END, TRIP_START, make_expense
from expenses.models import Status
from trips.models import Participant, Trip


def test_trip_creation(trip):
    """Поездка сохраняется с переданными значениями."""
    saved = Trip.objects.get(pk=trip.pk)
    assert saved.name == "Тестовая поездка"
    assert saved.start_date == TRIP_START
    assert saved.end_date == TRIP_END
    assert saved.budget == Decimal("50000")
    assert str(saved) == "Тестовая поездка"


def test_trip_slug_from_name(trip):
    """Пустой slug заполняется латиницей по названию."""
    assert trip.slug == "testovaia-poezdka"
    assert trip.get_absolute_url() == "/trips/testovaia-poezdka/"


def test_same_names_get_different_slugs(trip):
    twin = Trip.objects.create(
        name=trip.name, start_date=TRIP_START, end_date=TRIP_END
    )
    assert twin.slug == "testovaia-poezdka-2"


def test_digit_only_slug_is_invalid(trip):
    """Адрес из цифр спутался бы со старым адресом /trips/<номер>/."""
    trip.slug = "2026"
    with pytest.raises(ValidationError) as error:
        trip.full_clean()
    assert "slug" in error.value.message_dict


def test_trip_cannot_end_before_start(db):
    """Ограничение базы trip_dates_in_order."""
    with pytest.raises(IntegrityError), transaction.atomic():
        Trip.objects.create(
            name="Наоборот",
            start_date=date(2026, 7, 5),
            end_date=date(2026, 7, 1),
        )


def test_trip_duration_counts_both_days(trip):
    assert trip.duration == 5


def test_participant_belongs_to_trip(trip, participants):
    """Связь «многие к одному»: участники доступны из поездки."""
    anna = participants[0]
    assert anna.trip == trip
    assert list(trip.participants.all()) == participants
    assert str(anna) == "Анна (Тестовая поездка)"


def test_participant_names_unique_in_trip(trip, participants):
    with pytest.raises(IntegrityError), transaction.atomic():
        Participant.objects.create(trip=trip, name="Анна")


def test_same_name_allowed_in_other_trip(participants, another_trip):
    person = Participant.objects.create(trip=another_trip, name="Анна")
    assert person.pk is not None


def test_trip_and_expense_are_linked(trip, expense):
    """Расход виден из поездки, поездка — из расхода."""
    assert expense.trip == trip
    assert list(trip.expenses.all()) == [expense]


def test_total_skips_cancelled(trip, expense, cancelled_expense):
    """В сумму поездки входят только действующие расходы."""
    assert trip.get_total() == expense.amount


def test_deleting_trip_deletes_expenses(trip, expense):
    """CASCADE: удалили поездку — удалились участники и расходы."""
    trip.delete()
    assert not Participant.objects.exists()
    assert not expense.__class__.objects.exists()


@pytest.mark.parametrize(
    ("budget", "spent", "level"),
    [
        (None, "100", "none"),
        ("10000", "1000", "ok"),
        ("10000", "8000", "warning"),
        ("10000", "12000", "over"),
    ],
)
def test_budget_level(user, trip, participants, budget, spent, level):
    """Цвет бюджета: нет бюджета, в норме, почти потрачен, превышен."""
    trip.budget = Decimal(budget) if budget else None
    trip.save()
    make_expense(user, trip, participants, amount=Decimal(spent))
    assert trip.budget_level == level


def test_budget_numbers(user, trip, participants):
    make_expense(user, trip, participants, amount=Decimal("20000"))
    make_expense(
        user, trip, participants,
        amount=Decimal("5000"), status=Status.CANCELLED,
    )
    assert trip.used_percent == 40
    assert trip.budget_diff == Decimal("30000")

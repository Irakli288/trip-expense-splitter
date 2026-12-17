"""Форма расхода: проверки полей и правила сервиса.

Главные правила:
- дата расхода попадает в дни поездки;
- плательщик и участники — из этой же поездки;
- действующий расход нельзя внести дважды (та же поездка,
  название, дата и сумма), а отмененный расходу не мешает;
- при редактировании расход не считается дубликатом самого себя.
"""

import pytest

from db.testing import make_expense
from expenses.forms import ExpenseFilterForm, ExpenseForm

DUPLICATE_MESSAGE = "Такой расход уже учтен в поездке"


def test_valid_data(expense_data):
    form = ExpenseForm(data=expense_data())
    assert form.is_valid(), form.errors
    assert form.cleaned_data["title"] == "Продукты"
    assert len(form.cleaned_data["split_between"]) == 3


@pytest.mark.parametrize(
    "bad_date",
    ["2026-06-30", "2026-07-06"],
    ids=["day-before-trip", "day-after-trip"],
)
def test_date_outside_trip_rejected(expense_data, bad_date):
    """Расход нельзя записать на день вне поездки."""
    form = ExpenseForm(data=expense_data(expense_date=bad_date))
    assert not form.is_valid()
    assert "expense_date" in form.errors
    assert "01.07.2026 по 05.07.2026" in form.errors["expense_date"][0]


@pytest.mark.parametrize("edge_date", ["2026-07-01", "2026-07-05"])
def test_first_and_last_day_allowed(expense_data, edge_date):
    assert ExpenseForm(data=expense_data(expense_date=edge_date)).is_valid()


def test_active_duplicate_rejected(expense, expense_data):
    """Тот же действующий расход повторно не принимается."""
    form = ExpenseForm(data=expense_data(
        title=expense.title,
        amount=str(expense.amount),
        expense_date=expense.expense_date.isoformat(),
    ))
    assert not form.is_valid()
    assert DUPLICATE_MESSAGE in form.non_field_errors()[0]


def test_duplicate_ignores_case_and_spaces(expense, expense_data):
    form = ExpenseForm(data=expense_data(
        title="  БИЛЕТЫ на поезд ",
        amount="3000",
        expense_date=expense.expense_date.isoformat(),
    ))
    assert not form.is_valid()
    assert DUPLICATE_MESSAGE in form.non_field_errors()[0]


def test_cancelled_expense_does_not_block(cancelled_expense, expense_data):
    """Отмененный расход не входит в расчет, поэтому не мешает."""
    form = ExpenseForm(data=expense_data(
        title=cancelled_expense.title,
        amount=str(cancelled_expense.amount),
        expense_date=cancelled_expense.expense_date.isoformat(),
    ))
    assert form.is_valid(), form.errors


def test_same_title_other_day_is_not_duplicate(expense, expense_data):
    form = ExpenseForm(data=expense_data(
        title=expense.title, amount="3000", expense_date="2026-07-04",
    ))
    assert form.is_valid(), form.errors


def test_edit_without_changes(expense, expense_data):
    """Сохранение расхода без изменений: себе он не дубликат."""
    form = ExpenseForm(
        data=expense_data(
            title=expense.title,
            amount=str(expense.amount),
            expense_date=expense.expense_date.isoformat(),
        ),
        instance=expense,
    )
    assert form.is_valid(), form.errors


def test_edit_into_duplicate_rejected(expense, user, trip, participants,
                                      expense_data):
    """Второй расход нельзя исправить так, чтобы он совпал с первым."""
    second = make_expense(user, trip, participants, title="Такси")
    form = ExpenseForm(
        data=expense_data(
            title=expense.title,
            amount=str(expense.amount),
            expense_date=expense.expense_date.isoformat(),
        ),
        instance=second,
    )
    assert not form.is_valid()
    assert DUPLICATE_MESSAGE in form.non_field_errors()[0]


def test_trip_cannot_be_changed_when_editing(expense, expense_data,
                                             another_trip):
    """У сохраненного расхода поле поездки отключено."""
    form = ExpenseForm(
        data=expense_data(trip=another_trip.pk), instance=expense
    )
    assert form.fields["trip"].disabled
    assert form.is_valid(), form.errors
    assert form.cleaned_data["trip"] == expense.trip


def test_people_from_other_trip_rejected(expense_data, another_trip):
    stranger = another_trip.participants.get()
    form = ExpenseForm(data=expense_data(split_between=[stranger.pk]))
    assert not form.is_valid()
    assert "Глеб" in form.errors["split_between"][0]


def test_choices_limited_to_trip(trip, participants, another_trip):
    """Форма для поездки предлагает только ее участников."""
    form = ExpenseForm(trip=trip)
    assert list(form.fields["payer"].queryset) == participants
    stranger = another_trip.participants.get()
    assert stranger not in form.fields["split_between"].queryset


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("amount", "0"),
        ("amount", "-100"),
        ("title", "12345"),
        ("title", ""),
        ("split_between", []),
        ("category", "казино"),
    ],
)
def test_bad_field_values(expense_data, field, value):
    form = ExpenseForm(data=expense_data(**{field: value}))
    assert not form.is_valid()
    assert field in form.errors


def test_filter_form_defaults(db):
    form = ExpenseFilterForm(data={"q": "  такси  "})
    assert form.is_valid()
    assert form.cleaned_data["q"] == "такси"
    assert form.cleaned_data["sort"] == "date"


def test_filter_form_rejects_unknown_sort(db):
    form = ExpenseFilterForm(data={"sort": "password"})
    assert not form.is_valid()
    assert "sort" in form.errors


def test_filter_form_trips_of_user(user, expense, another_trip):
    """В выборе поездки только поездки, где у пользователя есть расходы."""
    form = ExpenseFilterForm(user=user)
    assert list(form.fields["trip"].queryset) == [expense.trip]

"""Маршруты приложения expenses."""

import pytest
from django.urls import resolve, reverse

from expenses import views


@pytest.mark.parametrize(
    ("name", "args", "url"),
    [
        ("expenses:list", [], "/expenses/"),
        ("expenses:statistics", [], "/expenses/statistics/"),
        ("expenses:create", [], "/expenses/create/"),
        ("expenses:detail", [5], "/expenses/5/"),
        ("expenses:update", [5], "/expenses/5/edit/"),
        ("expenses:cancel", [5], "/expenses/5/cancel/"),
    ],
)
def test_reverse_gives_url(name, args, url):
    assert reverse(name, args=args) == url


@pytest.mark.parametrize(
    ("url", "view_class"),
    [
        ("/expenses/", views.ExpenseListView),
        ("/expenses/create/", views.ExpenseCreateView),
        ("/expenses/5/", views.ExpenseDetailView),
        ("/expenses/5/edit/", views.ExpenseUpdateView),
    ],
)
def test_class_based_routes(url, view_class):
    assert resolve(url).func.view_class is view_class


def test_function_routes():
    assert resolve("/expenses/5/cancel/").func is views.expense_cancel
    assert resolve("/expenses/statistics/").func is views.statistics


def test_expense_number_passed_to_view():
    assert resolve("/expenses/42/edit/").kwargs == {"expense_id": 42}


def test_create_is_not_taken_as_number():
    """create/ стоит раньше <int:expense_id>/ и не путается с номером."""
    assert resolve("/expenses/create/").url_name == "create"

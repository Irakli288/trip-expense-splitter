"""Страница статистики расходов."""

from decimal import Decimal

from django.urls import reverse

from db.testing import make_expense
from expenses.models import Status

STATISTICS_URL = reverse("expenses:statistics")


def make_mixed_expenses(user, trip, participants):
    """Два действующих расхода (один крупный) и один отмененный."""
    make_expense(user, trip, participants, title="Жилье",
                 category="жилье", amount=Decimal("12000"))
    make_expense(user, trip, participants, title="Обед",
                 category="еда", amount=Decimal("1500"))
    make_expense(user, trip, participants, title="Экскурсия",
                 category="развлечения", amount=Decimal("20000"),
                 status=Status.CANCELLED)


def test_statistics_opens(authenticated_client, user, trip, participants):
    make_mixed_expenses(user, trip, participants)
    response = authenticated_client.get(STATISTICS_URL)
    assert response.status_code == 200
    assert "expenses/statistics.html" in [t.name for t in response.templates]


def test_statistics_by_status(authenticated_client, user, trip,
                              participants):
    make_mixed_expenses(user, trip, participants)
    rows = authenticated_client.get(STATISTICS_URL).context["by_status"]
    counts = {row["status"]: row["expenses_count"] for row in rows}
    assert counts == {Status.ACTIVE: 2, Status.CANCELLED: 1}


def test_statistics_skips_cancelled(authenticated_client, user, trip,
                                    participants):
    """Отмененная экскурсия на 20 000 ₽ не попадает в топ и категории."""
    make_mixed_expenses(user, trip, participants)
    context = authenticated_client.get(STATISTICS_URL).context
    assert [e.title for e in context["top_expenses"]] == ["Жилье", "Обед"]
    categories = [row["category"] for row in context["categories"]]
    assert "развлечения" not in categories
    assert context["large_count"] == 1


def test_statistics_min_total(authenticated_client, user, trip,
                              participants):
    """Категории дороже порога (HAVING)."""
    make_mixed_expenses(user, trip, participants)
    context = authenticated_client.get(
        STATISTICS_URL, {"min_total": "10000"}
    ).context
    assert [row["category"] for row in context["big_categories"]] == [
        "жилье"
    ]


def test_statistics_on_empty_database(authenticated_client):
    response = authenticated_client.get(STATISTICS_URL)
    assert response.status_code == 200
    assert list(response.context["top_expenses"]) == []

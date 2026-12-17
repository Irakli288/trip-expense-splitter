"""Страницы поездок: список, поиск, страница поездки, расчет."""

from django.urls import reverse

from db.testing import TRIP_START
from trips.models import Trip

LIST_URL = reverse("trips:list")


def test_trip_list(client, trip, another_trip):
    """Список открыт гостю, поездки идут по дате начала."""
    response = client.get(LIST_URL)
    assert response.status_code == 200
    assert list(response.context["trips"]) == [trip, another_trip]
    assert response.context["title"] == "Поездки"


def test_trip_list_search(client, trip, another_trip):
    response = client.get(LIST_URL, {"q": "другая"})
    assert list(response.context["trips"]) == [another_trip]
    assert response.context["query"] == "другая"


def test_trip_list_paginated(client, db):
    """По 5 поездок на странице, кривой номер страницы — первая."""
    for number in range(7):
        Trip.objects.create(
            name=f"Поездка {number}", start_date=TRIP_START,
            end_date=TRIP_START,
        )
    first = client.get(LIST_URL)
    assert len(first.context["trips"]) == 5
    assert first.context["is_paginated"]
    second = client.get(LIST_URL, {"page": 2})
    assert len(second.context["trips"]) == 2
    broken = client.get(LIST_URL, {"page": "abc"})
    assert broken.status_code == 200
    assert broken.context["page_obj"].number == 1


def test_trip_detail(client, trip, participants, expense):
    response = client.get(trip.get_absolute_url())
    assert response.status_code == 200
    assert response.context["trip"] == trip
    assert list(response.context["participants"]) == participants
    assert list(response.context["expenses"]) == [expense]
    assert response.context["title"] == "Поездка: Тестовая поездка"
    assert "Билеты на поезд" in response.content.decode()


def test_trip_detail_unknown_slug(client, db):
    assert client.get("/trips/net-takoi-poezdki/").status_code == 404


def test_old_url_redirects_to_slug(client, trip):
    response = client.get(reverse("trips:by_id", args=[trip.pk]))
    assert response.status_code == 301
    assert response.url == trip.get_absolute_url()


def test_old_url_unknown_number(client, db):
    assert client.get("/trips/999/").status_code == 404


def test_settlement(client, trip, expense):
    """Расчет: Анна заплатила 3000 за троих, двое должны ей по 1000."""
    response = client.get(reverse("trips:settlement", args=[trip.slug]))
    assert response.status_code == 200
    transfers = [
        (debtor.name, creditor.name, amount)
        for debtor, creditor, amount in response.context["transfers"]
    ]
    assert sorted(transfers) == [
        ("Борис", "Анна", 1000), ("Вера", "Анна", 1000),
    ]


def test_settlement_ignores_cancelled(client, trip, cancelled_expense):
    response = client.get(reverse("trips:settlement", args=[trip.slug]))
    assert response.context["transfers"] == []


def test_settlement_unknown_trip(client, db):
    response = client.get(reverse("trips:settlement", args=["net"]))
    assert response.status_code == 404

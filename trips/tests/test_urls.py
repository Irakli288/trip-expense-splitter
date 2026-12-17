"""Маршруты приложения trips: имена и представления."""

import pytest
from django.urls import resolve, reverse

from trips import views


@pytest.mark.parametrize(
    ("name", "kwargs", "url"),
    [
        ("trips:list", {}, "/trips/"),
        ("trips:by_id", {"trip_id": 7}, "/trips/7/"),
        (
            "trips:detail",
            {"slug": "poezdka-v-kazan"},
            "/trips/poezdka-v-kazan/",
        ),
        (
            "trips:settlement",
            {"slug": "poezdka-v-kazan"},
            "/trips/poezdka-v-kazan/settlement/",
        ),
    ],
)
def test_reverse_gives_url(name, kwargs, url):
    assert reverse(name, kwargs=kwargs) == url


def test_number_and_slug_go_to_different_views():
    """/trips/7/ — старый адрес по номеру, /trips/<slug>/ — новый."""
    assert resolve("/trips/7/").func is views.trip_by_id
    match = resolve("/trips/poezdka/")
    assert match.func.view_class is views.TripDetailView
    assert match.kwargs == {"slug": "poezdka"}


def test_list_and_settlement_views():
    assert resolve("/trips/").func.view_class is views.TripListView
    assert resolve("/trips/poezdka/settlement/").func is views.trip_settlement

"""Маршрут главной страницы."""

from django.urls import resolve, reverse

from homepage.views import HomePageView


def test_index_url_name():
    """Имя homepage:index дает адрес корня сайта."""
    assert reverse("homepage:index") == "/"


def test_index_url_resolves_to_view():
    """Адрес / обрабатывает HomePageView."""
    match = resolve("/")
    assert match.func.view_class is HomePageView
    assert match.view_name == "homepage:index"

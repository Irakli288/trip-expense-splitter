"""Тесты ПР13: классовые представления, пагинация и примесь DataMixin."""

from datetime import date

from django.test import TestCase
from django.views.generic import (
    CreateView,
    DetailView,
    ListView,
    TemplateView,
    UpdateView,
)

from db.testing import ProjectDataMixin
from homepage.views import HomePageView
from splitter.utils import DataMixin
from trips.models import Trip
from trips.views import TripDetailView, TripListView

from expenses.models import Expense
from expenses.views import (
    ExpenseCreateView,
    ExpenseDetailView,
    ExpenseListView,
    ExpenseUpdateView,
)


class ClassBasedViewsTests(ProjectDataMixin, TestCase):
    def test_pages_use_class_based_views(self):
        pages = {
            "/": (HomePageView, TemplateView),
            "/trips/": (TripListView, ListView),
            "/trips/poezdka-v-kazan/": (TripDetailView, DetailView),
            "/expenses/": (ExpenseListView, ListView),
            "/expenses/1/": (ExpenseDetailView, DetailView),
            "/expenses/create/": (ExpenseCreateView, CreateView),
            "/expenses/1/edit/": (ExpenseUpdateView, UpdateView),
        }
        for url, (view_class, base_class) in pages.items():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.status_code, 200)
                view = response.resolver_match.func.view_class
                self.assertIs(view, view_class)
                self.assertTrue(issubclass(view, base_class))
                # Примесь стоит раньше основного класса представления.
                mro = view.__mro__
                self.assertLess(mro.index(DataMixin), mro.index(base_class))

    def test_titles_from_mixin(self):
        titles = {
            "/": "Главная",
            "/trips/": "Поездки",
            "/trips/poezdka-v-kazan/": "Поездка: Поездка в Казань",
            "/expenses/": "Расходы",
            "/expenses/1/": "Расход «Аренда квартиры»",
            "/expenses/create/": "Новый расход",
            "/expenses/1/edit/": "Изменить расход",
        }
        for url, title in titles.items():
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertEqual(response.context["title"], title)
                self.assertContains(
                    response,
                    f"<title>{title} – Сервис расходов поездки</title>",
                    html=True,
                )

    def test_titles_do_not_leak_between_views(self):
        # Заголовок одной страницы не попадает в общий словарь класса.
        self.client.get("/expenses/create/")
        self.client.get("/expenses/1/edit/")
        self.assertEqual(DataMixin.extra_context, {})
        response = self.client.get("/expenses/create/")
        self.assertEqual(response.context["title"], "Новый расход")

    def test_list_extra_context(self):
        response = self.client.get("/expenses/")
        self.assertContains(response, "Поиск, отбор и сортировка ваших")
        self.assertEqual(response.context["paginator"].per_page, 5)
        self.assertTrue(response.context["is_paginated"])
        self.assertEqual(len(response.context["expenses"]), 5)
        # Итог считается по всем найденным расходам, а не по странице.
        self.assertEqual(response.context["summary"]["expenses_count"], 6)

    def test_bad_page_number(self):
        response = self.client.get("/expenses/", {"page": "abc"})
        self.assertEqual(response.context["page_obj"].number, 1)
        response = self.client.get("/expenses/", {"page": "100"})
        self.assertEqual(response.context["page_obj"].number, 2)

    def test_filter_kept_between_pages(self):
        response = self.client.get(
            "/expenses/", {"trip": 1, "sort": "-amount"}
        )
        self.assertFalse(response.context["is_paginated"])
        response = self.client.get("/expenses/", {"sort": "title"})
        self.assertContains(response, 'href="?sort=title&amp;page=2"')

    def test_trip_list_pagination(self):
        for number in range(3, 9):
            Trip.objects.create(
                name=f"Поездка {number}",
                start_date=date(2027, 1, number),
                end_date=date(2027, 1, number + 1),
            )
        response = self.client.get("/trips/")
        self.assertEqual(len(response.context["trips"]), 5)
        self.assertContains(response, "Всего поездок: 8")
        response = self.client.get("/trips/", {"page": 2})
        self.assertEqual(len(response.context["trips"]), 3)
        response = self.client.get("/trips/", {"q": "казань"})
        self.assertEqual(response.context["paginator"].count, 1)

    def test_create_view_with_trip(self):
        response = self.client.get("/expenses/create/", {"trip": 2})
        self.assertEqual(response.context["trip"].pk, 2)
        self.assertTrue(response.context["form"].fields["trip"].disabled)
        response = self.client.get("/expenses/create/", {"trip": 999})
        self.assertEqual(response.status_code, 404)

    def test_update_keeps_form_checks(self):
        expense = Expense.objects.get(pk=1)
        response = self.client.post(f"/expenses/{expense.pk}/edit/", {
            "title": expense.title,
            "amount": "100",
            "category": expense.category,
            "expense_date": "2030-01-01",
            "payer": expense.payer_id,
            "split_between": [expense.payer_id],
        })
        # Дата вне поездки: форма из ПР11 показывает ошибку.
        self.assertEqual(response.status_code, 200)
        self.assertIn("expense_date", response.context["form"].errors)
        expense.refresh_from_db()
        self.assertNotEqual(expense.amount, 100)

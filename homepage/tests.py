from django.contrib.auth import get_user_model
from django.test import TestCase, override_settings

from db.testing import ProjectDataMixin
from expenses.models import Expense, Status


class HomepageTests(ProjectDataMixin, TestCase):
    def test_index(self):
        response = self.client.get("/")
        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "homepage/index.html")
        self.assertTemplateUsed(response, "base.html")
        self.assertTemplateUsed(response, "includes/navigation.html")
        self.assertContains(response, "bootstrap.min.css")
        self.assertContains(response, 'href="/trips/"')
        self.assertContains(response, 'href="/expenses/statistics/"')

    def test_summary_from_orm(self):
        response = self.client.get("/")
        summary = response.context["summary"]
        self.assertEqual(summary["trips_count"], 2)
        self.assertEqual(summary["participants_count"], 5)
        self.assertEqual(summary["expenses_count"], 6)
        self.assertEqual(summary["expenses_total"], 71000)
        self.assertEqual(summary["max_amount"], 25500)
        self.assertContains(response, "71\xa0000 ₽")

    def test_summary_without_cancelled(self):
        Expense.objects.filter(pk=1).update(status=Status.CANCELLED)
        response = self.client.get("/")
        summary = response.context["summary"]
        self.assertEqual(summary["expenses_count"], 5)
        self.assertEqual(summary["expenses_total"], 45500)
        self.assertEqual(summary["max_amount"], 18000)
        self.assertContains(response, "Отмененных расходов: 1")

    def test_index_queries(self):
        # Сводка, поездки, участники и число поездок для меню
        # плюс сессия, пользователь и его права (ПР14).
        with self.assertNumQueries(8):
            self.client.get("/")

    def test_static_files(self):
        response = self.client.get("/")
        self.assertContains(response, "/static/homepage/css/style.css")
        self.assertContains(response, "/static/homepage/img/logo.png")
        self.assertContains(response, "/static/homepage/js/main.js")
        self.assertContains(response, 'id="current-year"')

    @override_settings(DEBUG=False)
    def test_custom_404(self):
        response = self.client.get("/nonexistent/")
        self.assertEqual(response.status_code, 404)
        self.assertTemplateUsed(response, "404.html")
        self.assertContains(
            response, "страница не найдена", status_code=404
        )


class EmptyDatabaseTests(TestCase):
    """Пустая база: страницы открываются и показывают нули."""

    def setUp(self):
        user = get_user_model().objects.create_user("new", name="Новый")
        self.client.force_login(user)

    def test_pages_without_data(self):
        response = self.client.get("/")
        self.assertEqual(response.context["summary"]["expenses_total"], 0)
        self.assertContains(self.client.get("/trips/"), "Поездок пока нет")
        self.assertContains(
            self.client.get("/expenses/"), "Расходы не найдены."
        )
        self.assertContains(
            self.client.get("/expenses/statistics/"), "Данные отсутствуют."
        )

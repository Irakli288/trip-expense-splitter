"""Тестовые данные для Django-тестов.

Перед тестами класса данные проходят тот же путь, что и настоящие:
JSON → временная база SQLite (как в ПР7) → тестовая база Django
через скрипт переноса import_sqlite_to_orm. Так тесты заодно
проверяют, что перенос не теряет записи и связи.
"""

import tempfile
from datetime import date
from decimal import Decimal
from pathlib import Path

from db import import_json, import_sqlite_to_orm
from expenses.models import Category, Expense, Status


TEST_PASSWORD = "test-pass-2026"
# Даты поездки из фикстуры trip (conftest.py). Заданы явно:
# результат тестов не зависит от дня, в который их запускают.
TRIP_START = date(2026, 7, 1)
TRIP_END = date(2026, 7, 5)


def make_expense(owner, trip, people, **fields):
    """Создает расход и делит его между участниками people."""
    values = {
        "title": "Билеты на поезд",
        "amount": Decimal("3000.00"),
        "category": Category.TRANSPORT,
        "expense_date": TRIP_START,
        "payer": people[0],
        "status": Status.ACTIVE,
    }
    values.update(fields)
    expense = Expense.objects.create(owner=owner, trip=trip, **values)
    expense.split_between.set(people)
    return expense


class ProjectDataMixin:
    """Заполняет тестовую базу Django данными проекта из JSON.

    Все перенесенные расходы принадлежат пользователю cls.owner,
    и перед каждым тестом клиент входит под ним: так страницы расходов,
    закрытые для гостей с ПР14, проверяются на тех же данных.
    """

    login_owner = True

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        from django.contrib.auth import get_user_model

        cls.owner = get_user_model().objects.create_user(
            "owner", "owner@example.com", TEST_PASSWORD, name="Ираклий"
        )
        with tempfile.TemporaryDirectory() as folder:
            source_db = Path(folder) / "source.sqlite"
            import_json.main(source_db)
            import_sqlite_to_orm.transfer(source_db, owner=cls.owner)

    def setUp(self):
        super().setUp()
        if self.login_owner:
            self.client.force_login(self.owner)

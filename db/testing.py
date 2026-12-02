"""Тестовые данные для Django-тестов.

Перед тестами класса данные проходят тот же путь, что и настоящие:
JSON → временная база SQLite (как в ПР7) → тестовая база Django
через скрипт переноса import_sqlite_to_orm. Так тесты заодно
проверяют, что перенос не теряет записи и связи.
"""

import tempfile
from pathlib import Path

from db import import_json, import_sqlite_to_orm


TEST_PASSWORD = "test-pass-2026"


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

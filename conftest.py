"""Общие фикстуры pytest для тестов всех приложений.

Фикстуры создают записи в тестовой базе, которую pytest-django
создает перед тестами и удаляет после них. Каждый тест работает
в своей транзакции, и после теста она откатывается: данные одного
теста не видны другому, а рабочая база db.sqlite3 не трогается.

Фикстуры здесь лежат в корне проекта, поэтому их видят тесты
всех приложений (homepage, trips, expenses, users) без импорта.
"""

from datetime import date
from decimal import Decimal

import pytest
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.test import Client

from expenses.models import Category, Expense, Status
from trips.models import Participant, Trip

# get_user_model() берет модель из AUTH_USER_MODEL (users.User).
User = get_user_model()

TEST_PASSWORD = "test_password123"
# Даты тестовой поездки заданы явно: результат тестов
# не зависит от того, в какой день их запускают.
TRIP_START = date(2026, 7, 1)
TRIP_END = date(2026, 7, 5)


# ---------- Пользователи ----------

@pytest.fixture
def user(db):
    """Тестовый пользователь. create_user() сохраняет хеш пароля."""
    return User.objects.create_user(
        username="test_user",
        email="test_user@example.com",
        password=TEST_PASSWORD,
        name="Тестовый пользователь",
    )


@pytest.fixture
def another_user(db):
    """Второй пользователь: для проверок доступа к чужим расходам."""
    return User.objects.create_user(
        username="another_user",
        email="another_user@example.com",
        password=TEST_PASSWORD,
        name="Другой пользователь",
    )


@pytest.fixture
def manager(db):
    """Менеджер расходов: группа с правами смотреть, менять, отменять."""
    group = Group.objects.create(name="Менеджеры расходов")
    group.permissions.set(
        Permission.objects.filter(
            content_type__app_label="expenses",
            codename__in=["view_expense", "change_expense", "cancel_expense"],
        )
    )
    person = User.objects.create_user(
        username="manager",
        email="manager@example.com",
        password=TEST_PASSWORD,
        name="Менеджер",
    )
    person.groups.add(group)
    return person


# ---------- Поездки и участники ----------

@pytest.fixture
def trip(db):
    """Поездка с 1 по 5 июля 2026 года и бюджетом 50 000 ₽."""
    return Trip.objects.create(
        name="Тестовая поездка",
        start_date=TRIP_START,
        end_date=TRIP_END,
        budget=Decimal("50000"),
    )


@pytest.fixture
def participants(trip):
    """Три участника тестовой поездки."""
    return [
        Participant.objects.create(trip=trip, name=name)
        for name in ("Анна", "Борис", "Вера")
    ]


@pytest.fixture
def another_trip(db):
    """Вторая поездка со своим участником."""
    other = Trip.objects.create(
        name="Другая поездка",
        start_date=date(2026, 8, 10),
        end_date=date(2026, 8, 12),
    )
    Participant.objects.create(trip=other, name="Глеб")
    return other


# ---------- Расходы ----------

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


@pytest.fixture
def expense(user, trip, participants):
    """Действующий расход пользователя user."""
    return make_expense(user, trip, participants)


@pytest.fixture
def cancelled_expense(user, trip, participants):
    """Отмененный расход user с теми же данными, что у expense."""
    return make_expense(user, trip, participants, status=Status.CANCELLED)


@pytest.fixture
def another_expense(another_user, trip, participants):
    """Расход, который добавил другой пользователь."""
    return make_expense(
        another_user,
        trip,
        participants,
        title="Ужин в ресторане",
        amount=Decimal("4500.00"),
        category=Category.FOOD,
        expense_date=date(2026, 7, 2),
        payer=participants[1],
    )


@pytest.fixture
def expense_data(trip, participants):
    """Данные формы расхода (как из браузера); поля можно заменить."""

    def build(**overrides):
        data = {
            "trip": trip.pk,
            "title": "Продукты",
            "amount": "1200.50",
            "category": Category.FOOD,
            "expense_date": "2026-07-03",
            "payer": participants[0].pk,
            "split_between": [person.pk for person in participants],
        }
        data.update(overrides)
        return data

    return build


# ---------- Клиенты ----------

@pytest.fixture
def authenticated_client(client, user):
    """Клиент, вошедший как user. force_login() не проверяет пароль."""
    client.force_login(user)
    return client


@pytest.fixture
def another_client(another_user):
    """Отдельный клиент, вошедший как another_user."""
    other = Client()
    other.force_login(another_user)
    return other


@pytest.fixture
def manager_client(manager):
    """Клиент, вошедший как менеджер расходов."""
    other = Client()
    other.force_login(manager)
    return other

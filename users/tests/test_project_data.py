"""Тесты ПР14: пользователи, вход, пароли, почта и разграничение доступа."""

import re
from datetime import date
from decimal import Decimal

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.models import Group, Permission
from django.core import mail
from django.test import TestCase

from db.testing import TEST_PASSWORD, ProjectDataMixin
from expenses.models import Expense, Status

from users.models import User


def make_user(username, **extra):
    extra.setdefault("name", username.capitalize())
    extra.setdefault("email", f"{username}@example.com")
    return User.objects.create_user(username, password=TEST_PASSWORD, **extra)


class UserModelTests(TestCase):
    def test_custom_model_in_settings(self):
        self.assertEqual(settings.AUTH_USER_MODEL, "users.User")
        self.assertIs(get_user_model(), User)
        self.assertEqual(User.REQUIRED_FIELDS, ["email", "name"])

    def test_password_is_hashed(self):
        user = make_user("anna", name="Анна")
        self.assertEqual(str(user), "Анна")
        self.assertNotEqual(user.password, TEST_PASSWORD)
        self.assertTrue(user.password.startswith("pbkdf2_sha256$"))
        self.assertTrue(user.check_password(TEST_PASSWORD))

    def test_str_without_name(self):
        self.assertEqual(str(User(username="max")), "max")


class RegisterTests(TestCase):
    def data(self, **changes):
        data = {
            "username": "anna",
            "name": "Анна",
            "email": "Anna@Example.com",
            "password1": "Trip-Split-2026",
            "password2": "Trip-Split-2026",
        }
        data.update(changes)
        return data

    def test_page(self):
        response = self.client.get("/users/register/")
        self.assertTemplateUsed(response, "registration/register.html")
        self.assertEqual(
            list(response.context["form"].fields),
            ["username", "name", "email", "password1", "password2"],
        )

    def test_register(self):
        response = self.client.post("/users/register/", self.data())
        self.assertRedirects(response, "/users/register/done/")
        user = User.objects.get(username="anna")
        self.assertEqual(user.name, "Анна")
        self.assertEqual(user.email, "anna@example.com")
        self.assertTrue(user.check_password("Trip-Split-2026"))
        response = self.client.get("/users/register/done/")
        self.assertContains(response, "Учетная запись создана")
        self.assertContains(response, 'href="/users/login/"')

    def test_errors(self):
        make_user("anna")
        cases = {
            "username": self.data(),
            "password2": self.data(username="max", password2="другой"),
            "email": self.data(username="max", email="не-почта"),
            "name": self.data(username="max", name="123"),
        }
        for field, data in cases.items():
            with self.subTest(field=field):
                response = self.client.post("/users/register/", data)
                self.assertEqual(response.status_code, 200)
                self.assertIn(field, response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)

    def test_email_must_be_free(self):
        make_user("anna")
        response = self.client.post(
            "/users/register/",
            self.data(username="max", email="ANNA@example.com"),
        )
        self.assertContains(response, "уже указана у другого пользователя")

    def test_weak_password(self):
        response = self.client.post(
            "/users/register/",
            self.data(password1="12345678", password2="12345678"),
        )
        self.assertIn("password2", response.context["form"].errors)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = make_user("anna", name="Анна")

    def test_login_and_logout(self):
        response = self.client.get("/")
        self.assertContains(response, 'href="/users/login/"')
        response = self.client.post(
            "/users/login/",
            {"username": "anna", "password": TEST_PASSWORD},
        )
        self.assertRedirects(response, "/")
        response = self.client.get("/")
        self.assertTrue(response.context["user"].is_authenticated)
        self.assertContains(response, "Анна")
        self.assertContains(response, 'action="/users/logout/"')
        self.assertNotContains(response, 'href="/users/login/"')
        response = self.client.post("/users/logout/")
        self.assertRedirects(response, "/")
        response = self.client.get("/")
        self.assertFalse(response.context["user"].is_authenticated)

    def test_login_page_keeps_site_name(self):
        response = self.client.get("/users/login/")
        self.assertEqual(response.context["site_name"],
                         "Сервис расходов поездки")
        self.assertContains(
            response, "<title>Вход – Сервис расходов поездки</title>",
            html=True,
        )

    def test_wrong_password(self):
        response = self.client.post(
            "/users/login/", {"username": "anna", "password": "wrong"}
        )
        self.assertContains(response, "Неверное имя пользователя или пароль.")
        self.assertFalse(response.context["user"].is_authenticated)

    def test_logout_only_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get("/users/logout/").status_code, 405)

    def test_next_after_login(self):
        response = self.client.post(
            "/users/login/?next=/users/profile/",
            {
                "username": "anna",
                "password": TEST_PASSWORD,
                "next": "/users/profile/",
            },
        )
        self.assertRedirects(response, "/users/profile/")


class ProfileTests(TestCase):
    def setUp(self):
        self.user = make_user("anna", name="Анна")
        make_user("max")

    def test_only_for_logged_in(self):
        response = self.client.get("/users/profile/")
        self.assertRedirects(response, "/users/login/?next=/users/profile/")

    def test_edit_profile(self):
        self.client.force_login(self.user)
        response = self.client.get("/users/profile/")
        self.assertContains(response, 'value="anna" readonly')
        self.assertEqual(
            list(response.context["form"].fields), ["name", "email"]
        )
        response = self.client.post("/users/profile/", {
            "name": "Анна К.",
            "email": "new@example.com",
            # Логина в форме нет: подмена в POST ничего не меняет.
            "username": "hacker",
        }, follow=True)
        self.assertContains(response, "Профиль сохранен.")
        self.user.refresh_from_db()
        self.assertEqual(self.user.name, "Анна К.")
        self.assertEqual(self.user.email, "new@example.com")
        self.assertEqual(self.user.username, "anna")

    def test_email_of_other_user(self):
        self.client.force_login(self.user)
        response = self.client.post(
            "/users/profile/", {"name": "Анна", "email": "max@example.com"}
        )
        self.assertIn("email", response.context["form"].errors)


class PasswordTests(TestCase):
    def setUp(self):
        self.user = make_user("anna", name="Анна")

    def test_change_password(self):
        response = self.client.get("/users/password-change/")
        self.assertRedirects(
            response, "/users/login/?next=/users/password-change/"
        )
        self.client.force_login(self.user)
        response = self.client.post("/users/password-change/", {
            "old_password": TEST_PASSWORD,
            "new_password1": "New-Trip-Pass-27",
            "new_password2": "New-Trip-Pass-27",
        })
        self.assertRedirects(response, "/users/password-change/done/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("New-Trip-Pass-27"))

    def test_change_needs_old_password(self):
        self.client.force_login(self.user)
        response = self.client.post("/users/password-change/", {
            "old_password": "wrong",
            "new_password1": "New-Trip-Pass-27",
            "new_password2": "New-Trip-Pass-27",
        })
        self.assertIn("old_password", response.context["form"].errors)

    def test_reset_password_by_email(self):
        response = self.client.post(
            "/users/password-reset/", {"email": "anna@example.com"}
        )
        self.assertRedirects(response, "/users/password-reset/done/")
        self.assertEqual(len(mail.outbox), 1)
        letter = mail.outbox[0]
        self.assertEqual(letter.to, ["anna@example.com"])
        self.assertEqual(letter.from_email, "splitter@example.com")
        self.assertIn("Восстановление пароля", letter.subject)
        self.assertIn("Здравствуйте, Анна!", letter.body)
        link = re.search(r"http://testserver(\S+)", letter.body).group(1)
        # Первый переход меняет токен в адресе на сессию.
        response = self.client.get(link, follow=True)
        self.assertTrue(response.context["validlink"])
        set_password_url = response.redirect_chain[-1][0]
        response = self.client.post(set_password_url, {
            "new_password1": "Reset-Trip-Pass-27",
            "new_password2": "Reset-Trip-Pass-27",
        })
        self.assertRedirects(response, "/users/password-reset/complete/")
        self.user.refresh_from_db()
        self.assertTrue(self.user.check_password("Reset-Trip-Pass-27"))
        # После смены пароля старая ссылка больше не работает.
        response = self.client.get(link, follow=True)
        self.assertFalse(response.context["validlink"])

    def test_unknown_email(self):
        response = self.client.post(
            "/users/password-reset/", {"email": "nobody@example.com"}
        )
        # Та же страница, что и для настоящей почты, но письма нет.
        self.assertRedirects(response, "/users/password-reset/done/")
        self.assertEqual(len(mail.outbox), 0)


class AccessTests(ProjectDataMixin, TestCase):
    """Расходы видит и меняет только автор (все 6 расходов — owner)."""

    login_owner = False

    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.other = make_user("max", name="Максим")
        cls.other_expense = Expense.objects.create(
            owner=cls.other, trip_id=2, title="Палатка",
            amount=Decimal("7000"), expense_date=date(2027, 7, 11),
            payer_id=4,
        )
        cls.other_expense.split_between.set([4, 5])

    def test_guest_goes_to_login(self):
        pages = [
            "/expenses/",
            "/expenses/1/",
            "/expenses/create/",
            "/expenses/1/edit/",
        ]
        for url in pages:
            with self.subTest(url=url):
                response = self.client.get(url)
                self.assertRedirects(response, f"/users/login/?next={url}")
        response = self.client.post("/expenses/1/cancel/")
        self.assertRedirects(
            response, "/users/login/?next=/expenses/1/cancel/"
        )
        self.assertEqual(Expense.objects.get(pk=1).status, Status.ACTIVE)

    def test_public_pages_stay_open(self):
        for url in ["/", "/trips/", "/trips/poezdka-v-kazan/",
                    "/trips/poezdka-v-kazan/settlement/",
                    "/expenses/statistics/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 200)

    def test_list_has_only_own_expenses(self):
        self.client.force_login(self.other)
        response = self.client.get("/expenses/")
        self.assertEqual(
            [expense.title for expense in response.context["expenses"]],
            ["Палатка"],
        )
        # Фильтры не расширяют выборку чужими расходами.
        response = self.client.get("/expenses/", {"q": "аренда"})
        self.assertEqual(response.context["summary"]["expenses_count"], 0)
        # В фильтре только поездки, где у пользователя есть расходы.
        trips = response.context["form"].fields["trip"].queryset
        self.assertEqual([trip.pk for trip in trips], [2])
        self.client.force_login(self.owner)
        response = self.client.get("/expenses/")
        self.assertEqual(response.context["summary"]["expenses_count"], 6)

    def test_foreign_expense_is_404(self):
        self.client.force_login(self.other)
        for url in ["/expenses/1/", "/expenses/1/edit/"]:
            with self.subTest(url=url):
                self.assertEqual(self.client.get(url).status_code, 404)
        response = self.client.post("/expenses/1/edit/", {"title": "Чужое"})
        self.assertEqual(response.status_code, 404)
        response = self.client.post("/expenses/1/cancel/")
        self.assertEqual(response.status_code, 404)
        self.assertEqual(Expense.objects.get(pk=1).status, Status.ACTIVE)
        # Свой расход открывается и отменяется.
        own = f"/expenses/{self.other_expense.pk}/"
        self.assertEqual(self.client.get(own).status_code, 200)
        self.client.post(own + "cancel/")
        self.other_expense.refresh_from_db()
        self.assertEqual(self.other_expense.status, Status.CANCELLED)

    def test_owner_set_by_server(self):
        self.client.force_login(self.other)
        response = self.client.post("/expenses/create/?trip=2", {
            "title": "Газовый баллон",
            "amount": "900",
            "category": "транспорт",
            "expense_date": "2027-07-12",
            "payer": 5,
            "split_between": [4, 5],
            # Подмена автора в POST игнорируется: поля нет в форме.
            "owner": self.owner.pk,
        })
        expense = Expense.objects.get(title="Газовый баллон")
        self.assertRedirects(response, expense.get_absolute_url())
        self.assertEqual(expense.owner, self.other)

    def test_buttons_only_for_allowed(self):
        self.client.force_login(self.other)
        response = self.client.get("/trips/poezdka-v-kazan/")
        # Чужие расходы на странице поездки — без ссылок.
        self.assertNotContains(response, 'href="/expenses/1/"')
        response = self.client.get("/trips/pokhod-na-altai/")
        self.assertContains(
            response, f'href="/expenses/{self.other_expense.pk}/"'
        )

    def test_manager_group(self):
        managers = Group.objects.create(name="Менеджеры расходов")
        managers.permissions.set(Permission.objects.filter(
            content_type__app_label="expenses",
            codename__in=["view_expense", "change_expense"],
        ))
        self.other.groups.add(managers)
        self.client.force_login(self.other)
        response = self.client.get("/expenses/")
        self.assertTrue(response.context["is_manager"])
        self.assertContains(response, "Менеджер</span>")
        self.assertEqual(response.context["summary"]["expenses_count"], 7)
        self.assertEqual(self.client.get("/expenses/1/edit/").status_code, 200)
        # Права отменять чужие расходы у группы нет.
        self.assertEqual(
            self.client.post("/expenses/1/cancel/").status_code, 404
        )
        # Без группы права пропадают со следующего запроса.
        self.other.groups.remove(managers)
        response = self.client.get("/expenses/")
        self.assertFalse(response.context["is_manager"])
        self.assertEqual(response.context["summary"]["expenses_count"], 1)

    def test_custom_permission_from_code(self):
        perm = Permission.objects.get(
            codename="cancel_expense", content_type__app_label="expenses"
        )
        self.assertEqual(perm.name, "Может отменять любые расходы")
        self.other.user_permissions.add(perm)
        user = User.objects.get(pk=self.other.pk)  # права без кэша
        self.assertTrue(user.has_perm("expenses.cancel_expense"))
        self.client.force_login(self.other)
        self.client.post("/expenses/1/cancel/")
        self.assertEqual(Expense.objects.get(pk=1).status, Status.CANCELLED)
        self.other.user_permissions.remove(perm)
        user = User.objects.get(pk=self.other.pk)
        self.assertFalse(user.has_perm("expenses.cancel_expense"))
        self.assertEqual(
            self.client.post("/expenses/2/cancel/").status_code, 404
        )


class UserAdminTests(ProjectDataMixin, TestCase):
    login_owner = False

    def test_admin_pages(self):
        admin = User.objects.create_superuser(
            "admin", "admin@example.com", TEST_PASSWORD, name="Админ"
        )
        self.client.force_login(admin)
        response = self.client.get("/admin/users/user/")
        self.assertContains(response, "owner@example.com")
        response = self.client.get(
            f"/admin/users/user/{self.owner.pk}/change/"
        )
        self.assertContains(response, "Дополнительная информация")
        self.assertContains(response, "Добавленные расходы")
        self.assertContains(response, "Аренда квартиры")
        response = self.client.get("/admin/users/user/add/")
        self.assertContains(response, 'name="name"')

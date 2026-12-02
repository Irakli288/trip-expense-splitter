"""Модель пользователя сервиса.

Своя модель на основе AbstractUser: логин, пароль, почта, флаги
is_staff/is_superuser, группы и права достаются от Django, а сверху
добавлено имя для отображения на сайте. В настройках модель подключена
через AUTH_USER_MODEL, а связи с пользователем в других моделях
пишутся через settings.AUTH_USER_MODEL.
"""

from django.contrib.auth.models import AbstractUser
from django.db import models


class User(AbstractUser):
    name = models.CharField(
        "имя",
        max_length=150,
        help_text="Как показывать пользователя на сайте.",
    )

    # Что еще спросит команда createsuperuser (логин и пароль — всегда).
    REQUIRED_FIELDS = ["email", "name"]

    class Meta:
        verbose_name = "пользователь"
        verbose_name_plural = "пользователи"

    def __str__(self):
        return self.name or self.username

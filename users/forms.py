"""Формы пользователей: вход, регистрация, профиль, пароли.

Все формы наследуют стандартные формы Django и добавляют только
подписи, оформление Bootstrap и свои проверки. Проверку пароля,
хеширование и работу с сессией по-прежнему делает Django.
"""

from django import forms
from django.contrib.auth.forms import (
    AuthenticationForm,
    PasswordChangeForm,
    PasswordResetForm,
    SetPasswordForm,
    UserCreationForm,
)

from splitter.forms import BootstrapFormMixin

from .models import User


class LoginForm(BootstrapFormMixin, AuthenticationForm):
    """Вход: проверку логина и пароля делает AuthenticationForm."""

    error_messages = {
        **AuthenticationForm.error_messages,
        "invalid_login": "Неверное имя пользователя или пароль.",
    }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["username"].label = "Логин"
        self.fields["password"].label = "Пароль"


def check_email_free(email, user=None):
    """Почта не занята другим пользователем.

    По почте восстанавливают пароль, поэтому два аккаунта с одной
    почтой получили бы письма друг друга. Регистр букв не важен.
    """
    others = User.objects.filter(email__iexact=email)
    if user is not None:
        others = others.exclude(pk=user.pk)
    if others.exists():
        raise forms.ValidationError(
            "Эта почта уже указана у другого пользователя."
        )
    return email


class CustomUserCreationForm(BootstrapFormMixin, UserCreationForm):
    """Регистрация. Пароль проверяют валидаторы из настроек Django."""

    username = forms.CharField(
        label="Логин",
        max_length=150,
        help_text="Буквы, цифры и символы @ . + - _. Нужен для входа.",
    )
    name = forms.CharField(
        label="Имя для отображения",
        max_length=150,
        help_text="Так вас будут видеть на сайте.",
    )
    email = forms.EmailField(
        label="Электронная почта",
        help_text="Понадобится, если вы забудете пароль.",
    )

    class Meta:
        model = User
        fields = ("username", "name", "email")

    field_order = ["username", "name", "email", "password1", "password2"]

    def clean_name(self):
        name = self.cleaned_data["name"].strip()
        if not any(char.isalpha() for char in name):
            raise forms.ValidationError("Имя должно содержать буквы.")
        return name

    def clean_email(self):
        return check_email_free(self.cleaned_data["email"].lower())


class UserProfileForm(BootstrapFormMixin, forms.ModelForm):
    """Профиль: меняются только имя и почта, логин — нет."""

    class Meta:
        model = User
        fields = ("name", "email")
        labels = {
            "name": "Имя для отображения",
            "email": "Электронная почта",
        }

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        # В модели почта необязательна, а в профиле нужна для
        # восстановления пароля.
        self.fields["email"].required = True

    def clean_email(self):
        return check_email_free(
            self.cleaned_data["email"].lower(), self.instance
        )


# Стандартные формы паролей с оформлением Bootstrap.
class StyledPasswordChangeForm(BootstrapFormMixin, PasswordChangeForm):
    pass


class StyledPasswordResetForm(BootstrapFormMixin, PasswordResetForm):
    pass


class StyledSetPasswordForm(BootstrapFormMixin, SetPasswordForm):
    pass

from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.views import LoginView
from django.contrib.messages.views import SuccessMessageMixin
from django.urls import reverse_lazy
from django.views.generic import CreateView, TemplateView, UpdateView

from splitter.context_processors import SITE_NAME
from splitter.utils import DataMixin

from .forms import CustomUserCreationForm, LoginForm, UserProfileForm


class UserLoginView(DataMixin, LoginView):
    """Вход: проверку логина, пароля и создание сессии делает LoginView.

    LoginView кладет в контекст site_name — домен сайта (127.0.0.1:8000),
    и он перекрыл бы название сервиса в меню и во вкладке. Возвращаем
    название сервиса.
    """

    form_class = LoginForm
    template_name = "registration/login.html"
    title_page = "Вход"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        context["site_name"] = SITE_NAME
        return context


class RegisterView(DataMixin, CreateView):
    """Регистрация. CreateView проверяет форму и сохраняет пользователя.

    Пароль сохраняет UserCreationForm через set_password(), то есть
    в базе лежит только его хеш.
    """

    form_class = CustomUserCreationForm
    template_name = "registration/register.html"
    success_url = reverse_lazy("users:register_done")
    title_page = "Регистрация"


class RegisterDoneView(DataMixin, TemplateView):
    template_name = "registration/register_done.html"
    title_page = "Регистрация завершена"


class ProfileUpdateView(
    LoginRequiredMixin, DataMixin, SuccessMessageMixin, UpdateView
):
    """Профиль текущего пользователя.

    Номера пользователя в адресе нет: get_object() всегда возвращает
    request.user, поэтому открыть или изменить чужой профиль нельзя.
    LoginRequiredMixin стоит первым: гостя он сразу отправит на вход.
    """

    form_class = UserProfileForm
    template_name = "registration/profile.html"
    success_url = reverse_lazy("users:profile")
    title_page = "Мой профиль"
    success_message = "Профиль сохранен."

    def get_object(self, queryset=None):
        return self.request.user

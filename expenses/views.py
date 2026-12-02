import math
from decimal import Decimal

from django.contrib import messages
from django.contrib.messages.views import SuccessMessageMixin
from django.db.models import Avg, Count, F, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST
from django.views.generic import CreateView, DetailView, ListView, UpdateView

from splitter.utils import DataMixin
from trips.models import BUDGET_WARNING_SHARE, Participant, Trip

from .forms import (
    DEFAULT_SORT,
    SORT_OPTIONS,
    ExpenseFilterForm,
    ExpenseForm,
)
from .models import Expense, Status

DEFAULT_MIN_TOTAL = 5000


def parse_number(text, default=0, number_type=float):
    """Превращает параметр из адреса в неотрицательное число.

    Если значение пустое или кривое, берется значение по умолчанию.
    Так опечатка в адресе не ломает страницу.
    """
    try:
        value = number_type(text)
    except (TypeError, ValueError, ArithmeticError):
        return default
    # Отсекаем nan и бесконечность, а потом отрицательные числа.
    if not math.isfinite(value) or value < 0:
        return default
    return value


class ExpenseListView(DataMixin, ListView):
    """Список расходов с поиском, фильтрами, сортировкой и страницами.

    Число расходов на странице (5) задает примесь DataMixin,
    разбивку на страницы делает сам ListView.
    """

    model = Expense
    template_name = "expenses/expense_list.html"
    # Под этим именем записи текущей страницы попадают в шаблон.
    context_object_name = "expenses"
    title_page = "Расходы"
    extra_context = {
        "page_description": "Поиск, отбор и сортировка расходов всех поездок.",
    }

    def get_queryset(self):
        # Форма проверяет параметры из адреса. Без параметров форма
        # не связана с данными (is_bound = False): это первое открытие.
        self.filter_form = ExpenseFilterForm(self.request.GET or None)
        # Проверяем форму один раз и запоминаем результат.
        self.filter_valid = (
            self.filter_form.is_bound and self.filter_form.is_valid()
        )
        filters = self.filter_form.cleaned_data if self.filter_valid else {}
        trip = filters.get("trip")
        category = filters.get("category")
        status = filters.get("status")
        min_amount = filters.get("min_amount")
        query = filters.get("q")
        sort = filters.get("sort") or DEFAULT_SORT

        # Поездку и плательщика берем тем же запросом, что и расходы.
        found = Expense.objects.with_relations()
        # Фильтры применяются только после успешной проверки формы.
        if trip:
            found = found.for_trip(trip.pk)
        if status:
            found = found.filter(status=status)
        if category:
            found = found.filter(category=category)
        if min_amount:
            found = found.filter(amount__gte=min_amount)
        if query:
            # Ищем в названии расхода, имени плательщика и поездке.
            found = found.search(query)
        return found.order_by(*SORT_OPTIONS[sort][1])

    def get_context_data(self, **kwargs):
        # Стандартный контекст ListView: expenses, page_obj,
        # paginator и is_paginated.
        context = super().get_context_data(**kwargs)
        # Итог по всем найденным расходам, а не только по странице.
        # object_list — уже отфильтрованная выборка из get_queryset(),
        # поэтому фильтры заново не применяются.
        context["summary"] = self.object_list.aggregate(
            expenses_count=Count("pk"),
            cancelled_count=Count("pk", filter=Q(status=Status.CANCELLED)),
            expenses_total=Coalesce(
                Sum("amount", filter=Q(status=Status.ACTIVE)), Decimal("0")
            ),
        )
        context["form"] = self.filter_form
        # Форма заполнена, но с ошибками: показываем предупреждение.
        context["filter_error"] = (
            self.filter_form.is_bound and not self.filter_valid
        )
        return context


class ExpenseDetailView(DataMixin, DetailView):
    """Карточка расхода. Нет такого расхода — страница 404."""

    model = Expense
    template_name = "expenses/expense_detail.html"
    context_object_name = "expense"
    # В адресе номер расхода называется expense_id, а не pk.
    pk_url_kwarg = "expense_id"

    def get_queryset(self):
        # Поездку и плательщика загружаем тем же запросом.
        return Expense.objects.with_relations()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        shares = list(self.object.split_between.order_by("pk"))
        return self.get_mixin_context(
            context,
            title=f"Расход «{self.object.title}»",
            shares=shares,
            share=self.object.get_share(len(shares)) if shares else 0,
        )


class ExpenseCreateView(DataMixin, SuccessMessageMixin, CreateView):
    """Новый расход. С адреса ?trip=<номер> поездка уже выбрана.

    Форма, ее проверки (даты, участники, дубликаты) и шаблон остались
    из ПР11. CreateView сам показывает пустую форму на GET, проверяет
    ее на POST и сохраняет расход. После сохранения — переход на
    страницу расхода (адрес дает Expense.get_absolute_url()).
    """

    model = Expense
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
    title_page = "Новый расход"
    success_message = "Расход «%(title)s» добавлен."

    def get_trip(self):
        """Поездка из адреса ?trip=<номер> или None."""
        trip_id = self.request.GET.get("trip", "")
        if not trip_id.isdigit():
            return None
        return get_object_or_404(Trip, pk=trip_id)

    def get_form_kwargs(self):
        # ExpenseForm принимает поездку отдельным аргументом.
        kwargs = super().get_form_kwargs()
        kwargs["trip"] = self.trip
        return kwargs

    def get(self, request, *args, **kwargs):
        self.trip = self.get_trip()
        return super().get(request, *args, **kwargs)

    def post(self, request, *args, **kwargs):
        self.trip = self.get_trip()
        return super().post(request, *args, **kwargs)

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context, trip=self.trip)


class ExpenseUpdateView(DataMixin, SuccessMessageMixin, UpdateView):
    """Редактирование расхода. Нет такого расхода — страница 404."""

    model = Expense
    form_class = ExpenseForm
    template_name = "expenses/expense_form.html"
    context_object_name = "expense"
    pk_url_kwarg = "expense_id"
    title_page = "Изменить расход"
    success_message = "Изменения сохранены."

    def get_queryset(self):
        return Expense.objects.select_related("trip")

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context, trip=self.object.trip)


@require_POST
def expense_cancel(request, expense_id):
    """Отмена расхода: меняется статус, запись не удаляется.

    Только POST: открыть адрес в браузере (GET) — ответ 405.
    Уже отмененный расход не найдется среди действующих — ответ 404.
    """
    expense = get_object_or_404(Expense.objects.active(), pk=expense_id)
    expense.cancel()
    messages.success(
        request,
        f"Расход «{expense.title}» отменен и больше не входит в расчет.",
    )
    return redirect(expense)


def statistics(request):
    min_total = parse_number(
        request.GET.get("min_total"), DEFAULT_MIN_TOTAL, Decimal
    )
    # Статистика считается только по действующим расходам.
    active = Expense.objects.active()
    paid_active = Q(paid_expenses__status=Status.ACTIVE)
    # values("category") + annotate() — это GROUP BY category.
    by_category = active.values("category").order_by()
    # Сколько расходов и на какую сумму в каждом статусе.
    by_status = (
        Expense.objects.values("status")
        .order_by("status")
        .annotate(expenses_count=Count("pk"), total=Sum("amount"))
    )
    context = {
        "categories": by_category.annotate(
            expenses_count=Count("pk"),
            total=Sum("amount"),
            average_amount=Avg("amount"),
            max_amount=Max("amount"),
        ).order_by("-total"),
        # Coalesce дает 0 тем, кто еще ни за что не платил:
        # такие участники тоже должны попасть в таблицу.
        "payers": Participant.objects.select_related("trip").annotate(
            expenses_count=Count("paid_expenses", filter=paid_active),
            paid_total=Coalesce(
                Sum("paid_expenses__amount", filter=paid_active),
                Decimal("0"),
            ),
        ).order_by("-paid_total", "name"),
        # Фильтр по уже посчитанной сумме — в SQL это HAVING.
        "big_categories": by_category.annotate(
            total=Sum("amount"),
        ).filter(total__gte=min_total).order_by("-total"),
        "budget_alerts": Trip.objects.with_totals()
        .exclude(budget__isnull=True)
        .filter(total__gte=F("budget") * BUDGET_WARNING_SHARE)
        .order_by((F("total") / F("budget")).desc()),
        "top_expenses": active.select_related("trip")
        .order_by("-amount", "pk")[:3],
        "by_status": [
            dict(row, label=Status(row["status"]).label)
            for row in by_status
        ],
        # is_large считает сама база, поэтому по нему можно фильтровать.
        "large_count": active.filter(is_large=True).count(),
        "min_total": request.GET.get("min_total", DEFAULT_MIN_TOTAL),
    }
    return render(request, "expenses/statistics.html", context)

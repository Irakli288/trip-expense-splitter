from django.shortcuts import get_object_or_404, redirect, render
from django.views.generic import DetailView, ListView

import models as domain
from models.settlement import get_settlement_status
from expenses.choices import Status
from splitter.search import text_search
from splitter.utils import DataMixin

from .models import Trip


class TripListView(DataMixin, ListView):
    """Список поездок с поиском по части названия: ?q=казань."""

    template_name = "trips/trip_list.html"
    context_object_name = "trips"
    title_page = "Поездки"

    def get_queryset(self):
        self.query = self.request.GET.get("q", "").strip()
        # Порядок задаем явно: в запросе с GROUP BY Django не применяет
        # Meta.ordering, а без порядка страницы списка могут «плыть».
        trips_data = Trip.objects.with_totals().order_by("start_date", "pk")
        if self.query:
            trips_data = trips_data.filter(text_search(self.query, "name"))
        return trips_data

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        return self.get_mixin_context(context, query=self.query)


def trip_by_id(request, trip_id):
    """Старые адреса /trips/1/ ведут на новые /trips/poezdka-v-kazan/."""
    trip = get_object_or_404(Trip.objects.only("slug"), pk=trip_id)
    return redirect(trip, permanent=True)


class TripDetailView(DataMixin, DetailView):
    """Страница поездки. Поездку ищем не по номеру, а по slug из адреса."""

    template_name = "trips/trip_detail.html"
    context_object_name = "trip"
    # Поле модели, по которому ищем поездку...
    slug_field = "slug"
    # ...и имя параметра в адресе <slug:slug>/.
    slug_url_kwarg = "slug"

    def get_queryset(self):
        # with_totals() добавляет сумму расходов для бейджа бюджета.
        return Trip.objects.with_totals()

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        trip = self.object
        return self.get_mixin_context(
            context,
            # Заголовок зависит от поездки, поэтому задаем его здесь.
            title=f"Поездка: {trip.name}",
            participants=trip.participants.all(),
            # select_related("payer") забирает плательщика тем же
            # запросом, иначе на каждую строку был бы еще один запрос.
            # Отмененные расходы тоже показываем, но серым цветом.
            expenses=trip.expenses.select_related("payer"),
            # Участники, которые не оплатили ни одного действующего расхода.
            not_paid=trip.participants.exclude(
                paid_expenses__status=Status.ACTIVE
            ),
        )


def load_settlement(record):
    """Собирает объект Settlement из ПР3 по поездке из базы.

    Балансы и переводы по-прежнему считает класс Settlement, поэтому
    записи моделей Django превращаются в объекты Trip, Participant
    и Expense из пакета models. Отмененные расходы в расчет не входят.
    """
    trip = domain.Trip(
        record.pk,
        record.name,
        record.start_date,
        record.end_date,
        float(record.budget or 0),
    )
    participants = {
        person.pk: domain.Participant(person.pk, person.name, trip)
        for person in record.participants.all()
    }
    # prefetch_related подгружает участников всех расходов одним
    # запросом, а не отдельным запросом на каждый расход.
    expenses = [
        domain.Expense(
            item.pk,
            trip,
            item.title,
            float(item.amount),
            participants[item.payer_id],
            [participants[person.pk] for person in item.split_between.all()],
            item.category,
            item.expense_date,
        )
        for item in record.expenses.active().prefetch_related(
            "split_between"
        )
    ]
    return domain.Settlement(trip, list(participants.values()), expenses)


def trip_settlement(request, slug):
    record = Trip.objects.filter(slug=slug).first()
    context = {"trip": record}
    if record is not None:
        settlement = load_settlement(record)
        context["balances"] = [
            {
                "participant": person,
                "balance": balance,
                "status": get_settlement_status(person.name, balance),
            }
            for person, balance in settlement.get_balances().items()
        ]
        context["transfers"] = settlement.get_transfers()
    return render(
        request,
        "trips/trip_settlement.html",
        context,
        status=404 if record is None else 200,
    )

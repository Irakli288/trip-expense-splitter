from decimal import Decimal

from django.db.models import Count, Max, Q, Sum
from django.db.models.functions import Coalesce
from django.views.generic import TemplateView

from expenses.models import Expense, Status
from splitter.utils import DataMixin
from trips.models import Participant, Trip


class HomePageView(DataMixin, TemplateView):
    """Главная страница. TemplateView сам вызывает render()."""

    template_name = "homepage/index.html"
    title_page = "Главная"

    def get_context_data(self, **kwargs):
        context = super().get_context_data(**kwargs)
        # Общие цифры по сервису: одной строкой aggregate() по расходам
        # и простым подсчетом поездок и участников. Отмененные расходы
        # в сумму не входят, их число показываем отдельно.
        summary = Expense.objects.aggregate(
            expenses_count=Count("pk", filter=Q(status=Status.ACTIVE)),
            expenses_total=Coalesce(
                Sum("amount", filter=Q(status=Status.ACTIVE)), Decimal("0")
            ),
            max_amount=Max("amount", filter=Q(status=Status.ACTIVE)),
            cancelled_count=Count("pk", filter=Q(status=Status.CANCELLED)),
        )
        summary["trips_count"] = Trip.objects.count()
        summary["participants_count"] = Participant.objects.count()
        return self.get_mixin_context(context, summary=summary)

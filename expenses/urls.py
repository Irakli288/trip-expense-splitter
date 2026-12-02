from django.urls import path

from . import views

app_name = "expenses"

urlpatterns = [
    # Классовые представления подключаются через as_view().
    path("", views.ExpenseListView.as_view(), name="list"),
    path("statistics/", views.statistics, name="statistics"),
    # Постоянный адрес create/ стоит раньше адресов с номером расхода.
    path("create/", views.ExpenseCreateView.as_view(), name="create"),
    path(
        "<int:expense_id>/",
        views.ExpenseDetailView.as_view(),
        name="detail",
    ),
    path(
        "<int:expense_id>/edit/",
        views.ExpenseUpdateView.as_view(),
        name="update",
    ),
    # Отмена осталась функцией: она только меняет статус по POST.
    path("<int:expense_id>/cancel/", views.expense_cancel, name="cancel"),
]

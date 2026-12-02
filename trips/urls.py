from django.urls import path

from . import views

app_name = "trips"

urlpatterns = [
    path("", views.TripListView.as_view(), name="list"),
    # Старый адрес по номеру поездки оставлен, чтобы не ломать ссылки.
    path("<int:trip_id>/", views.trip_by_id, name="by_id"),
    path("<slug:slug>/", views.TripDetailView.as_view(), name="detail"),
    path(
        "<slug:slug>/settlement/",
        views.trip_settlement,
        name="settlement",
    ),
]

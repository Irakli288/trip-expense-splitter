"""Админка пользователей."""

from django.contrib import admin
from django.contrib.auth.admin import UserAdmin

from expenses.models import Expense

from .models import User


class ExpenseInline(admin.TabularInline):
    """Расходы, которые добавил пользователь (только просмотр)."""

    model = Expense
    fk_name = "owner"
    extra = 0
    can_delete = False
    show_change_link = True
    fields = ["title", "trip", "amount", "expense_date", "status"]
    readonly_fields = fields
    verbose_name_plural = "добавленные расходы"

    def has_add_permission(self, request, obj=None):
        return False

    def get_queryset(self, request):
        return super().get_queryset(request).select_related("trip")


@admin.register(User)
class CustomUserAdmin(UserAdmin):
    list_display = (
        "id",
        "username",
        "name",
        "email",
        "is_staff",
        "is_active",
    )
    list_display_links = ("id", "username")
    search_fields = ("username", "name", "email")
    ordering = ("name",)
    list_per_page = 20
    inlines = (ExpenseInline,)
    # К стандартным разделам UserAdmin добавляем поле name.
    fieldsets = UserAdmin.fieldsets + (
        ("Дополнительная информация", {"fields": ("name",)}),
    )
    add_fieldsets = UserAdmin.add_fieldsets + (
        ("Дополнительная информация", {"fields": ("name", "email")}),
    )

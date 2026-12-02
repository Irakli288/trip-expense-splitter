"""Переменные, нужные шаблону навигации на каждой странице."""


def navigation_context(request):
    # has_perm берет права пользователя и его групп. Запрос к базе
    # делается один раз за обработку запроса: Django кэширует права.
    user = request.user
    return {
        "is_manager": user.is_authenticated
        and user.has_perm("expenses.change_expense"),
    }

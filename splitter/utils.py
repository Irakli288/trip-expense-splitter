"""Общие классы для представлений всех приложений проекта."""


class DataMixin:
    """Примесь с повторяющимися настройками классовых представлений.

    Что она берет на себя:
    - заголовок страницы (атрибут title_page попадает в шаблон
      как переменная title, а base.html выводит его во вкладке);
    - число записей на странице для всех списков (paginate_by);
    - дополнение контекста через get_mixin_context().

    В списке наследования примесь пишется первой:
    class ExpenseListView(DataMixin, ListView). Тогда Python находит
    ее атрибуты раньше атрибутов ListView (порядок MRO).
    """

    # Заголовок страницы по умолчанию.
    title_page = None
    # Сколько записей показывать на одной странице списка.
    paginate_by = 5
    # Постоянные данные для шаблона.
    extra_context = {}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        if self.title_page:
            # Делаем копию словаря: extra_context объявлен на уровне
            # класса и общий для всех представлений. Если писать прямо
            # в него, заголовок одной страницы попадет на другие.
            self.extra_context = {
                **(self.extra_context or {}),
                "title": self.title_page,
            }

    def paginate_queryset(self, queryset, page_size):
        """Разбивает выборку на страницы встроенным Paginator.

        Стандартный ListView на номер вроде ?page=abc или ?page=100
        отвечает ошибкой 404. Здесь используется Paginator.get_page():
        кривой номер заменяется первой страницей, слишком большой —
        последней. Так опечатка в адресе не ломает список.
        """
        paginator = self.get_paginator(
            queryset,
            page_size,
            orphans=self.get_paginate_orphans(),
            allow_empty_first_page=self.get_allow_empty(),
        )
        page = paginator.get_page(self.request.GET.get(self.page_kwarg))
        return paginator, page, page.object_list, page.has_other_pages()

    def get_mixin_context(self, context, **kwargs):
        """Добавляет в контекст заголовок и переданные значения.

        Нужен, когда заголовок зависит от объекта, например
        title=f"Поездка: {self.object.name}".
        """
        if self.title_page:
            context["title"] = self.title_page
        context.update(kwargs)
        return context

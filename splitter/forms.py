"""Общие классы форм для всех приложений проекта."""

from django import forms


class BootstrapFormMixin:
    """Добавляет полям формы классы Bootstrap.

    Так шаблону не нужно знать, какой виджет у какого поля:
    у списков класс form-select, у галочек form-check-input,
    у остальных полей form-control.
    """

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        for field in self.fields.values():
            widget = field.widget
            if isinstance(widget, forms.CheckboxSelectMultiple):
                css_class = "form-check-input"
            elif isinstance(widget, forms.Select):
                css_class = "form-select"
            else:
                css_class = "form-control"
            widget.attrs["class"] = css_class

    def full_clean(self):
        super().full_clean()
        # Поля с ошибками Bootstrap подсвечивает красным.
        for name in self.errors:
            if name in self.fields:
                widget = self.fields[name].widget
                widget.attrs["class"] += " is-invalid"

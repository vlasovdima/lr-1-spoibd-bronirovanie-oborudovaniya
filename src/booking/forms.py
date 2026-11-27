"""Формы для создания и редактирования оборудования и бронирований."""

from django import forms

from .models import Equipment, Reservation

DATETIME_INPUT_FORMATS = ["%Y-%m-%dT%H:%M", "%Y-%m-%d %H:%M:%S", "%Y-%m-%d %H:%M"]


class EquipmentForm(forms.ModelForm):
    """Форма добавления новой единицы оборудования в каталог."""

    class Meta:
        model = Equipment
        fields = ("name", "inventory_number", "is_active")


class ReservationForm(forms.ModelForm):
    """Форма бронирования оборудования без поля user (владелец задаётся сервером)."""

    start = forms.DateTimeField(
        label="Начало",
        input_formats=DATETIME_INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )
    end = forms.DateTimeField(
        label="Окончание",
        input_formats=DATETIME_INPUT_FORMATS,
        widget=forms.DateTimeInput(
            attrs={"type": "datetime-local"},
            format="%Y-%m-%dT%H:%M",
        ),
    )

    class Meta:
        model = Reservation
        fields = ("equipment", "start", "end", "purpose")

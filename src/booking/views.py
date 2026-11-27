"""Представления каталога оборудования и пользовательского CRUD бронирований."""

from datetime import date

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db.models import Count, Q
from django.shortcuts import get_object_or_404, redirect, render
from django.views.decorators.http import require_POST

from .forms import EquipmentForm, ReservationForm
from .models import Equipment, Reservation


@login_required
def equipment_list(request):
    """Список всего оборудования с признаком доступности и числом активных броней."""
    equipments = Equipment.objects.annotate(
        active_bookings=Count("reservations", filter=Q(reservations__confirmed=True))
    ).order_by("name")
    return render(
        request,
        "booking/equipment_list.html",
        {"equipments": equipments},
    )


@login_required
def equipment_create(request):
    """Добавление единицы оборудования в каталог через ModelForm."""
    form = EquipmentForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Оборудование добавлено в каталог.")
        return redirect("equipment_list")
    return render(request, "booking/equipment_form.html", {"form": form})


@login_required
def reservation_list(request):
    """Список бронирований текущего пользователя с фильтрацией по устройству и дате."""
    items = (
        Reservation.objects.filter(user=request.user)
        .select_related("equipment")
        .order_by("start")
    )
    selected_equipment = request.GET.get("equipment", "").strip()
    selected_date = request.GET.get("start_date", "").strip()
    filter_error = ""

    if selected_equipment.isdigit():
        items = items.filter(equipment_id=int(selected_equipment))

    if selected_date:
        try:
            parsed_date = date.fromisoformat(selected_date)
            items = items.filter(start__date=parsed_date)
        except ValueError:
            filter_error = "Некорректный формат даты фильтра. Используйте ГГГГ-ММ-ДД."

    return render(
        request,
        "booking/list.html",
        {
            "items": items,
            "equipments": Equipment.objects.order_by("name"),
            "selected_equipment": selected_equipment,
            "selected_date": selected_date,
            "filter_error": filter_error,
        },
    )


@login_required
def reservation_create(request):
    """Создание бронирования с серверной привязкой владельца и проверкой пересечений."""
    form = ReservationForm(request.POST or None)
    if request.method == "POST" and form.is_valid():
        obj = form.save(commit=False)
        obj.user = request.user
        obj.save()
        messages.success(request, "Бронирование успешно создано.")
        return redirect("reservation_list")
    return render(request, "booking/form.html", {"form": form, "is_edit": False})


@login_required
def reservation_edit(request, pk):
    """Редактирование только своей записи бронирования."""
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    form = ReservationForm(request.POST or None, instance=item)
    if request.method == "POST" and form.is_valid():
        form.save()
        messages.success(request, "Изменения бронирования сохранены.")
        return redirect("reservation_list")
    return render(
        request,
        "booking/form.html",
        {"form": form, "is_edit": True, "item": item},
    )


@login_required
@require_POST
def reservation_cancel(request, pk):
    """Отмена своей брони без удаления строки из БД для сохранения истории."""
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    if item.confirmed:
        item.confirmed = False
        item.save(update_fields=["confirmed"])
        messages.info(request, "Бронирование отменено, интервал освобождён.")
    return redirect("reservation_list")


@login_required
@require_POST
def reservation_delete(request, pk):
    """Полное удаление своей записи бронирования (только методом POST)."""
    item = get_object_or_404(Reservation, pk=pk, user=request.user)
    item.delete()
    messages.info(request, "Запись бронирования удалена.")
    return redirect("reservation_list")

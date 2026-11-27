"""Модели предметной области: оборудование и бронирования."""

from django.conf import settings
from django.core.exceptions import ValidationError
from django.db import models


class Equipment(models.Model):
    """Единица оборудования, доступная для бронирования."""

    name = models.CharField(max_length=120, verbose_name="Название")
    inventory_number = models.CharField(
        max_length=30,
        unique=True,
        verbose_name="Инвентарный номер",
    )
    is_active = models.BooleanField(default=True, verbose_name="Доступно")

    class Meta:
        verbose_name = "Оборудование"
        verbose_name_plural = "Оборудование"
        ordering = ["name"]

    def __str__(self):
        return f"{self.name} ({self.inventory_number})"


class Reservation(models.Model):
    """Запись бронирования оборудования на полуоткрытый интервал [start, end)."""

    equipment = models.ForeignKey(
        Equipment,
        on_delete=models.PROTECT,
        related_name="reservations",
        verbose_name="Оборудование",
    )
    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        verbose_name="Пользователь",
    )
    start = models.DateTimeField(verbose_name="Начало")
    end = models.DateTimeField(verbose_name="Окончание")
    confirmed = models.BooleanField(default=True, verbose_name="Подтверждено")
    purpose = models.CharField(max_length=250, verbose_name="Цель бронирования")

    class Meta:
        verbose_name = "Бронирование"
        verbose_name_plural = "Бронирования"
        ordering = ["start"]

    def clean(self):
        super().clean()
        # Запрещаем нулевую или отрицательную длительность интервала
        if self.start and self.end and self.start >= self.end:
            raise ValidationError({"end": "Окончание должно быть позже начала."})

        # Проверяем активность устройства и пересечения только для подтверждённых заявок
        if self.equipment_id and self.confirmed:
            if not self.equipment.is_active:
                raise ValidationError("Нельзя бронировать неактивное оборудование.")
            if self.start and self.end:
                conflicts = Reservation.objects.filter(
                    equipment_id=self.equipment_id,
                    confirmed=True,
                    start__lt=self.end,
                    end__gt=self.start,
                )
                # При обновлении записи исключаем её саму из поиска конфликтов
                if self.pk:
                    conflicts = conflicts.exclude(pk=self.pk)
                if conflicts.exists():
                    raise ValidationError(
                        "Выбранное оборудование уже забронировано на указанный период. "
                        "Выберите другое время."
                    )

    def __str__(self):
        return f"{self.equipment} / {self.start} - {self.end}"

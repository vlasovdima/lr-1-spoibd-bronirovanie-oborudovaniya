"""Команда наполнения базы учебными данными для быстрого старта."""

from datetime import datetime, timedelta

from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand
from django.utils import timezone

from booking.models import Equipment, Reservation


def _seed_users():
    User = get_user_model()
    admin_user, created = User.objects.get_or_create(
        username="admin",
        defaults={"is_staff": True, "is_superuser": True, "email": "admin@study.local"},
    )
    if created:
        admin_user.set_password("admin12345")
        admin_user.save()

    users = {}
    for uname in ("ivanov", "petrov"):
        user_obj, was_created = User.objects.get_or_create(username=uname)
        if was_created:
            user_obj.set_password("pass12345")
            user_obj.save()
        users[uname] = user_obj
    return users


def _seed_equipment():
    catalog = [
        ("NB-001", "Ноутбук Lenovo ThinkPad", True),
        ("PR-001", "Проектор Epson EB-X49", True),
        ("OSC-002", "Осциллограф Rigol DS1054Z", True),
        ("3DP-003", "3D-принтер Creality Ender-3", False),
    ]
    created_map = {}
    for inv, title, active in catalog:
        eq, _ = Equipment.objects.get_or_create(
            inventory_number=inv,
            defaults={"name": title, "is_active": active},
        )
        created_map[inv] = eq
    return created_map


def _seed_reservations(users, devices):
    if Reservation.objects.exists():
        return
    base_day = timezone.make_aware(datetime(2026, 11, 28, 10, 0))
    samples = [
        (devices["NB-001"], users["ivanov"], base_day, 2.0, True, "Лабораторная работа по базам данных"),
        (devices["PR-001"], users["ivanov"], base_day + timedelta(days=1), 1.5, False, "Демонстрация презентации (отменено)"),
        (devices["OSC-002"], users["petrov"], base_day, 3.0, True, "Снятие характеристик сигнала"),
    ]
    for eq, owner, start_dt, hours, is_conf, goal in samples:
        item = Reservation(
            equipment=eq,
            user=owner,
            start=start_dt,
            end=start_dt + timedelta(hours=hours),
            confirmed=is_conf,
            purpose=goal,
        )
        item.full_clean()
        item.save()


class Command(BaseCommand):
    help = "Создаёт тестовых пользователей, оборудование и начальные бронирования."

    def handle(self, *args, **options):
        users = _seed_users()
        devices = _seed_equipment()
        _seed_reservations(users, devices)
        self.stdout.write(self.style.SUCCESS("Демонстрационные данные успешно загружены."))

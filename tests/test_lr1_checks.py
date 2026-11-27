"""Автопроверки всех обязательных сценариев и крайних случаев ЛР №1."""

import os
import sys
import unittest
from datetime import datetime, timedelta
from pathlib import Path

SRC_DIR = Path(__file__).resolve().parents[1] / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")

import django  # noqa: E402

django.setup()

from django.contrib.auth import get_user_model  # noqa: E402
from django.core.exceptions import ValidationError  # noqa: E402
from django.db.models import ProtectedError  # noqa: E402
from django.test import TestCase  # noqa: E402
from django.test.utils import setup_databases, teardown_databases  # noqa: E402
from django.urls import reverse  # noqa: E402
from django.utils import timezone  # noqa: E402

from booking.models import Equipment, Reservation  # noqa: E402

_OLD_CONFIG = None


def setUpModule():
    global _OLD_CONFIG
    _OLD_CONFIG = setup_databases(verbosity=0, interactive=False)


def tearDownModule():
    if _OLD_CONFIG is not None:
        teardown_databases(_OLD_CONFIG, verbosity=0)


class LR1BookingVerificationTests(TestCase):
    """Полная проверка функциональности и ограничений ЛР №1 на изолированной БД."""

    def setUp(self):
        User = get_user_model()
        self.user1 = User.objects.create_user("user1", password="Password-123")
        self.user2 = User.objects.create_user("user2", password="Password-123")
        self.staff = User.objects.create_superuser("admin_test", "a@test.local", "Password-123")

        self.eq1 = Equipment.objects.create(name="Ноутбук", inventory_number="T-NB-1", is_active=True)
        self.eq2 = Equipment.objects.create(name="Проектор", inventory_number="T-PR-2", is_active=True)
        self.eq_off = Equipment.objects.create(name="Сканер", inventory_number="T-SC-3", is_active=False)

        self.t0 = timezone.make_aware(datetime(2026, 12, 1, 10, 0))
        self.t1 = self.t0 + timedelta(hours=2)

    def test_01_create_equipment_via_ui_and_admin_list(self):
        self.client.force_login(self.staff)
        resp = self.client.post(
            reverse("equipment_create"),
            {"name": "Осциллограф", "inventory_number": "T-OSC-9", "is_active": "on"},
        )
        self.assertEqual(resp.status_code, 302)
        self.assertTrue(Equipment.objects.filter(inventory_number="T-OSC-9").exists())

        admin_resp = self.client.get("/admin/booking/equipment/")
        self.assertEqual(admin_resp.status_code, 200)
        self.assertContains(admin_resp, "T-OSC-9")

    def test_02_create_valid_reservation_and_persistence(self):
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-12-01T10:00",
                "end": "2026-12-01T12:00",
                "purpose": "Защита проекта",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 1)
        item = Reservation.objects.first()
        self.assertEqual(item.user, self.user1)
        self.assertTrue(item.confirmed)

        # Повторный вход и чтение списка подтверждают сохранение в БД
        self.client.logout()
        self.client.force_login(self.user1)
        list_resp = self.client.get(reverse("reservation_list"))
        self.assertContains(list_resp, "Защита проекта")

    def test_03_invalid_interval_end_before_or_equal_start_rejected(self):
        self.client.force_login(self.user1)
        for bad_end in ("2026-12-01T10:00", "2026-12-01T09:00"):
            resp = self.client.post(
                reverse("reservation_create"),
                {
                    "equipment": self.eq1.pk,
                    "start": "2026-12-01T10:00",
                    "end": bad_end,
                    "purpose": "Неверный интервал",
                },
            )
            self.assertEqual(resp.status_code, 200)
            self.assertContains(resp, "Окончание должно быть позже начала")
        self.assertEqual(Reservation.objects.count(), 0)

    def test_04_overlapping_reservation_rejected_with_clear_message(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Первая бронь",
            confirmed=True,
        )
        self.client.force_login(self.user2)
        resp = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-12-01T11:00",
                "end": "2026-12-01T13:00",
                "purpose": "Конфликтная бронь",
            },
        )
        self.assertEqual(resp.status_code, 200)
        self.assertContains(resp, "Выбранное оборудование уже забронировано")
        self.assertEqual(Reservation.objects.count(), 1)

    def test_05_same_interval_for_other_equipment_allowed(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Бронь ноутбука",
            confirmed=True,
        )
        self.client.force_login(self.user2)
        resp = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq2.pk,
                "start": "2026-12-01T10:00",
                "end": "2026-12-01T12:00",
                "purpose": "Бронь проектора",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_06_touching_boundaries_allowed(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Утренний слот",
            confirmed=True,
        )
        self.client.force_login(self.user2)
        resp = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-12-01T12:00",
                "end": "2026-12-01T14:00",
                "purpose": "Следующий слот встык",
            },
        )
        self.assertEqual(resp.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_07_edit_own_reservation_without_self_conflict(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Исходная цель",
            confirmed=True,
        )
        self.client.force_login(self.user1)
        resp = self.client.post(
            reverse("reservation_edit", args=[item.pk]),
            {
                "equipment": self.eq1.pk,
                "start": "2026-12-01T10:30",
                "end": "2026-12-01T12:00",
                "purpose": "Обновлённая цель",
            },
        )
        self.assertEqual(resp.status_code, 302)
        item.refresh_from_db()
        self.assertEqual(item.purpose, "Обновлённая цель")

    def test_08_other_user_cannot_edit_cancel_or_delete(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Чужая бронь",
            confirmed=True,
        )
        self.client.force_login(self.user2)
        self.assertEqual(self.client.get(reverse("reservation_edit", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reservation_cancel", args=[item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("reservation_delete", args=[item.pk])).status_code, 404)
        item.refresh_from_db()
        self.assertTrue(item.confirmed)

    def test_09_cancel_keeps_history_and_frees_slot_and_get_delete_blocked(self):
        item = Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Отменяемая бронь",
            confirmed=True,
        )
        self.client.force_login(self.user1)
        # GET на удаление и отмену запрещён (@require_POST)
        self.assertEqual(self.client.get(reverse("reservation_delete", args=[item.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse("reservation_cancel", args=[item.pk])).status_code, 405)

        cancel_resp = self.client.post(reverse("reservation_cancel", args=[item.pk]))
        self.assertEqual(cancel_resp.status_code, 302)
        item.refresh_from_db()
        self.assertFalse(item.confirmed)

        # На отменённый слот можно создать новую бронь
        rebook_resp = self.client.post(
            reverse("reservation_create"),
            {
                "equipment": self.eq1.pk,
                "start": "2026-12-01T10:00",
                "end": "2026-12-01T12:00",
                "purpose": "Повторная бронь",
            },
        )
        self.assertEqual(rebook_resp.status_code, 302)
        self.assertEqual(Reservation.objects.count(), 2)

    def test_10_filtering_and_edge_cases(self):
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Фильтр Ноутбук День1",
            confirmed=True,
        )
        Reservation.objects.create(
            equipment=self.eq2,
            user=self.user1,
            start=self.t0 + timedelta(days=2),
            end=self.t1 + timedelta(days=2),
            purpose="Фильтр Проектор День3",
            confirmed=True,
        )
        Reservation.objects.create(
            equipment=self.eq1,
            user=self.user2,
            start=self.t0 + timedelta(days=5),
            end=self.t1 + timedelta(days=5),
            purpose="Чужая секретная бронь",
            confirmed=True,
        )

        self.client.force_login(self.user1)
        resp = self.client.get(reverse("reservation_list"), {"equipment": str(self.eq1.pk)})
        self.assertContains(resp, "Фильтр Ноутбук День1")
        self.assertNotContains(resp, "Фильтр Проектор День3")
        self.assertNotContains(resp, "Чужая секретная бронь")

        # Некорректная дата в фильтре не вызывает падение сервера 500
        bad_date_resp = self.client.get(reverse("reservation_list"), {"start_date": "bad-date"})
        self.assertEqual(bad_date_resp.status_code, 200)
        self.assertContains(bad_date_resp, "Некорректный формат даты фильтра")

        # Неактивное оборудование и PROTECT на удаление оборудования
        inactive_item = Reservation(
            equipment=self.eq_off,
            user=self.user1,
            start=self.t0,
            end=self.t1,
            purpose="Тест неактивного",
            confirmed=True,
        )
        with self.assertRaises(ValidationError):
            inactive_item.full_clean()

        with self.assertRaises(ProtectedError):
            self.eq1.delete()


if __name__ == "__main__":
    unittest.main()

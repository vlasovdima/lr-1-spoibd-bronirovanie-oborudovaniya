"""Маршруты приложения бронирования оборудования."""

from django.urls import path

from . import views

urlpatterns = [
    path("", views.reservation_list, name="reservation_list"),
    path("new/", views.reservation_create, name="reservation_create"),
    path("<int:pk>/edit/", views.reservation_edit, name="reservation_edit"),
    path("<int:pk>/cancel/", views.reservation_cancel, name="reservation_cancel"),
    path("<int:pk>/delete/", views.reservation_delete, name="reservation_delete"),
    path("equipment/", views.equipment_list, name="equipment_list"),
    path("equipment/new/", views.equipment_create, name="equipment_create"),
]

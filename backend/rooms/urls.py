from django.urls import path

from . import api

urlpatterns = [
    path("rooms/", api.create_room),
    path("rooms/<str:code>/", api.room_state),
    path("rooms/<str:code>/tracks/", api.add_track),
    path("rooms/<str:code>/<str:action>/", api.control),
]

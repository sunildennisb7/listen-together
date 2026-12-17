from django.contrib import admin

from .models import Room, Track


class TrackInline(admin.TabularInline):
    model = Track
    extra = 0


@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ["code", "name", "is_playing", "created"]
    exclude = ["host_key"]
    inlines = [TrackInline]

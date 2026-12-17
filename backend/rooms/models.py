import secrets
import string

from django.db import models
from django.db.models import F, Q
from django.utils import timezone

CODE_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"  # no 0/O or 1/I, easy to read out


def new_room_code():
    return "".join(secrets.choice(CODE_ALPHABET) for _ in range(6))


def new_host_key():
    return secrets.token_urlsafe(24)


class Room(models.Model):
    code = models.CharField(max_length=6, unique=True, default=new_room_code)
    name = models.CharField(max_length=60)
    host_key = models.CharField(max_length=64, default=new_host_key)
    created = models.DateTimeField(auto_now_add=True)

    # Playback state. The position is stored together with the moment it was
    # true, so any listener can work out where the song is right now.
    current_track = models.ForeignKey("Track", null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    is_playing = models.BooleanField(default=False)
    position = models.FloatField(default=0)
    position_at = models.DateTimeField(default=timezone.now)

    class Meta:
        constraints = [models.CheckConstraint(condition=Q(position__gte=0), name="position_not_negative")]

    def live_position(self, now=None):
        if not self.is_playing:
            return self.position
        now = now or timezone.now()
        return self.position + (now - self.position_at).total_seconds()

    def __str__(self):
        return f"{self.name} ({self.code})"


class Track(models.Model):
    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="tracks")
    title = models.CharField(max_length=120)
    url = models.URLField(max_length=500)
    added_by = models.CharField(max_length=40)
    order = models.PositiveIntegerField()
    played = models.BooleanField(default=False)

    class Meta:
        ordering = ["order"]
        constraints = [models.UniqueConstraint(fields=["room", "order"], name="one_track_per_queue_position")]

    def __str__(self):
        return self.title


class Listener(models.Model):
    """One open WebSocket connection in a room."""

    room = models.ForeignKey(Room, on_delete=models.CASCADE, related_name="listeners")
    name = models.CharField(max_length=40)
    channel_name = models.CharField(max_length=200, unique=True)
    joined = models.DateTimeField(auto_now_add=True)

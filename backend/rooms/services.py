from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.db import transaction
from django.db.models import Max
from django.utils import timezone

from .models import Room, Track


class NotAllowed(Exception):
    pass


def group_name(code):
    return f"room-{code}"


def check_host(room, key):
    if not key or key != room.host_key:
        raise NotAllowed("Only the host can control playback.")


def state(room, now=None):
    now = now or timezone.now()
    track = room.current_track
    return {
        "code": room.code,
        "name": room.name,
        "track": {"id": track.pk, "title": track.title, "url": track.url, "added_by": track.added_by} if track else None,
        "is_playing": room.is_playing,
        "position": round(room.live_position(now), 3),
        "server_time": now.timestamp(),
        "queue": [
            {"id": t.pk, "title": t.title, "added_by": t.added_by}
            for t in room.tracks.filter(played=False).exclude(pk=room.current_track_id)
        ],
        "listeners": sorted(room.listeners.values_list("name", flat=True)),
    }


def broadcast(room):
    layer = get_channel_layer()
    if layer is not None:
        async_to_sync(layer.group_send)(group_name(room.code), {"type": "room.state", "state": state(room)})


def add_track(room, title, url, added_by):
    with transaction.atomic():
        # Lock the room row so two people adding at once get different queue positions.
        room = Room.objects.select_for_update().get(pk=room.pk)
        last = room.tracks.aggregate(m=Max("order"))["m"] or 0
        track = Track.objects.create(room=room, title=title, url=url, added_by=added_by, order=last + 1)
        if room.current_track is None:
            _set_track(room, track, playing=False)
    room.refresh_from_db()
    broadcast(room)
    return track


def _set_track(room, track, playing):
    room.current_track = track
    room.is_playing = playing and track is not None
    room.position = 0
    room.position_at = timezone.now()
    room.save(update_fields=["current_track", "is_playing", "position", "position_at"])


def play(room, key):
    check_host(room, key)
    if room.current_track and not room.is_playing:
        room.position = room.live_position()
        room.position_at = timezone.now()
        room.is_playing = True
        room.save(update_fields=["is_playing", "position", "position_at"])
        broadcast(room)


def pause(room, key):
    check_host(room, key)
    if room.is_playing:
        now = timezone.now()
        room.position = room.live_position(now)
        room.position_at = now
        room.is_playing = False
        room.save(update_fields=["is_playing", "position", "position_at"])
        broadcast(room)


def seek(room, key, seconds):
    check_host(room, key)
    room.position = max(0.0, float(seconds))
    room.position_at = timezone.now()
    room.save(update_fields=["position", "position_at"])
    broadcast(room)


def next_track(room, key):
    check_host(room, key)
    with transaction.atomic():
        if room.current_track:
            Track.objects.filter(pk=room.current_track_id).update(played=True)
        upcoming = room.tracks.filter(played=False).exclude(pk=room.current_track_id).first()
        _set_track(room, upcoming, playing=True)
    broadcast(room)

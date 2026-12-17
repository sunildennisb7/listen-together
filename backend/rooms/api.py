from django.shortcuts import get_object_or_404
from rest_framework import status
from rest_framework.decorators import api_view
from rest_framework.response import Response

from . import services
from .models import Room
from .serializers import AddTrackSerializer, CreateRoomSerializer, SeekSerializer


def get_room(code):
    return get_object_or_404(Room, code=code.upper())


@api_view(["POST"])
def create_room(request):
    serializer = CreateRoomSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    room = Room.objects.create(name=serializer.validated_data["name"])
    return Response({"code": room.code, "host_key": room.host_key}, status=status.HTTP_201_CREATED)


@api_view(["GET"])
def room_state(request, code):
    return Response(services.state(get_room(code)))


@api_view(["POST"])
def add_track(request, code):
    serializer = AddTrackSerializer(data=request.data)
    serializer.is_valid(raise_exception=True)
    track = services.add_track(get_room(code), **serializer.validated_data)
    return Response({"id": track.pk}, status=status.HTTP_201_CREATED)


@api_view(["POST"])
def control(request, code, action):
    room = get_room(code)
    key = request.headers.get("X-Host-Key")
    try:
        if action == "play":
            services.play(room, key)
        elif action == "pause":
            services.pause(room, key)
        elif action == "next":
            services.next_track(room, key)
        elif action == "seek":
            serializer = SeekSerializer(data=request.data)
            serializer.is_valid(raise_exception=True)
            services.seek(room, key, serializer.validated_data["seconds"])
        else:
            return Response({"detail": "Unknown action."}, status=status.HTTP_404_NOT_FOUND)
    except services.NotAllowed as exc:
        return Response({"detail": str(exc)}, status=status.HTTP_403_FORBIDDEN)
    room.refresh_from_db()
    return Response(services.state(room))

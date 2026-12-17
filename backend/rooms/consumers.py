import time
from urllib.parse import parse_qs

from channels.db import database_sync_to_async
from channels.generic.websocket import AsyncJsonWebsocketConsumer

from . import services
from .models import Listener, Room


class RoomConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        self.code = self.scope["url_route"]["kwargs"]["code"].upper()
        query = parse_qs(self.scope.get("query_string", b"").decode())
        name = (query.get("name", [""])[0].strip() or "Guest")[:40]
        self.room = await self.join(name)
        if self.room is None:
            await self.close(code=4404)
            return
        self.group = services.group_name(self.code)
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.announce()

    async def disconnect(self, code):
        if getattr(self, "room", None):
            await self.leave()
            await self.channel_layer.group_discard(self.group, self.channel_name)
            await self.announce()

    async def receive_json(self, content, **kwargs):
        # Clock sync: the client sends its time, we answer with ours, and the
        # client works out the offset from the round trip.
        if content.get("type") == "ping":
            await self.send_json({"type": "pong", "client_time": content.get("client_time"), "server_time": time.time()})

    async def room_state(self, event):
        await self.send_json({"type": "state", "state": event["state"]})

    @database_sync_to_async
    def join(self, name):
        room = Room.objects.filter(code=self.code).first()
        if room:
            Listener.objects.create(room=room, name=name, channel_name=self.channel_name)
        return room

    @database_sync_to_async
    def leave(self):
        Listener.objects.filter(channel_name=self.channel_name).delete()

    @database_sync_to_async
    def announce(self):
        services.broadcast(Room.objects.get(pk=self.room.pk))

from channels.db import database_sync_to_async
from channels.testing import WebsocketCommunicator
from django.test import TransactionTestCase

from config.asgi import application
from rooms import services
from rooms.models import Room

SONG = "https://example.com/song.mp3"


class RoomSocketTests(TransactionTestCase):
    def setUp(self):
        self.room = Room.objects.create(name="Friday night")

    def connect(self, name):
        return WebsocketCommunicator(application, f"/ws/rooms/{self.room.code}/?name={name}")

    async def next_state(self, ws):
        event = await ws.receive_json_from(timeout=2)
        self.assertEqual(event["type"], "state")
        return event["state"]

    async def test_listeners_see_who_is_in_the_room(self):
        anu = self.connect("Anu")
        await anu.connect()
        self.assertEqual((await self.next_state(anu))["listeners"], ["Anu"])
        ravi = self.connect("Ravi")
        await ravi.connect()
        self.assertEqual((await self.next_state(anu))["listeners"], ["Anu", "Ravi"])
        await ravi.disconnect()
        self.assertEqual((await self.next_state(anu))["listeners"], ["Anu"])
        await anu.disconnect()

    async def test_host_play_reaches_every_listener(self):
        await database_sync_to_async(services.add_track)(self.room, "One", SONG, "anu")
        ws = self.connect("Ravi")
        await ws.connect()
        await self.next_state(ws)
        room = await database_sync_to_async(Room.objects.get)(pk=self.room.pk)
        await database_sync_to_async(services.play)(room, room.host_key)
        state = await self.next_state(ws)
        self.assertTrue(state["is_playing"])
        self.assertEqual(state["track"]["title"], "One")
        await ws.disconnect()

    async def test_ping_returns_server_time(self):
        ws = self.connect("Anu")
        await ws.connect()
        await self.next_state(ws)
        await ws.send_json_to({"type": "ping", "client_time": 123.0})
        pong = await ws.receive_json_from(timeout=2)
        self.assertEqual(pong["type"], "pong")
        self.assertEqual(pong["client_time"], 123.0)
        self.assertIn("server_time", pong)
        await ws.disconnect()

    async def test_unknown_room_is_rejected(self):
        ws = WebsocketCommunicator(application, "/ws/rooms/ZZZZZZ/?name=Anu")
        connected, code = await ws.connect()
        self.assertFalse(connected)
        self.assertEqual(code, 4404)

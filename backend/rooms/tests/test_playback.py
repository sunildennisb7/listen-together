from datetime import timedelta
from unittest import mock

from django.test import TestCase
from django.utils import timezone
from rest_framework.test import APIClient

from rooms import services
from rooms.models import CODE_ALPHABET, Room

SONG = "https://example.com/song.mp3"


class RoomTestCase(TestCase):
    def setUp(self):
        self.client = APIClient()
        r = self.client.post("/api/rooms/", {"name": "Friday night"})
        self.code, self.key = r.json()["code"], r.json()["host_key"]
        self.room = Room.objects.get(code=self.code)

    def host(self, action, **data):
        return self.client.post(f"/api/rooms/{self.code}/{action}/", data, HTTP_X_HOST_KEY=self.key)

    def add(self, title, by="anu"):
        return self.client.post(f"/api/rooms/{self.code}/tracks/", {"title": title, "url": SONG, "added_by": by})


class RoomTests(RoomTestCase):
    def test_room_code_is_readable(self):
        self.assertEqual(len(self.code), 6)
        self.assertTrue(set(self.code) <= set(CODE_ALPHABET))

    def test_codes_are_case_insensitive(self):
        self.assertEqual(self.client.get(f"/api/rooms/{self.code.lower()}/").status_code, 200)

    def test_host_key_is_never_in_state(self):
        self.assertNotIn(self.key, str(self.client.get(f"/api/rooms/{self.code}/").json()))


class QueueTests(RoomTestCase):
    def test_first_track_becomes_current_and_rest_queue(self):
        self.add("One")
        self.add("Two", by="ravi")
        state = self.client.get(f"/api/rooms/{self.code}/").json()
        self.assertEqual(state["track"]["title"], "One")
        self.assertFalse(state["is_playing"])
        self.assertEqual([t["title"] for t in state["queue"]], ["Two"])

    def test_next_moves_through_the_queue_and_stops_at_the_end(self):
        self.add("One")
        self.add("Two")
        state = self.host("next").json()
        self.assertEqual(state["track"]["title"], "Two")
        self.assertTrue(state["is_playing"])
        state = self.host("next").json()
        self.assertIsNone(state["track"])
        self.assertFalse(state["is_playing"])

    def test_bad_url_is_refused(self):
        r = self.client.post(f"/api/rooms/{self.code}/tracks/", {"title": "x", "url": "not a url", "added_by": "a"})
        self.assertEqual(r.status_code, 400)


class PlaybackTests(RoomTestCase):
    def setUp(self):
        super().setUp()
        self.add("One")

    def test_only_the_host_controls_playback(self):
        r = self.client.post(f"/api/rooms/{self.code}/play/", HTTP_X_HOST_KEY="wrong")
        self.assertEqual(r.status_code, 403)
        self.assertEqual(self.client.post(f"/api/rooms/{self.code}/play/").status_code, 403)

    def test_position_advances_while_playing_and_freezes_when_paused(self):
        start = timezone.now()
        with mock.patch("django.utils.timezone.now", return_value=start):
            self.host("play")
        with mock.patch("django.utils.timezone.now", return_value=start + timedelta(seconds=42)):
            self.assertAlmostEqual(self.client.get(f"/api/rooms/{self.code}/").json()["position"], 42, places=2)
            self.host("pause")
        with mock.patch("django.utils.timezone.now", return_value=start + timedelta(seconds=100)):
            state = self.client.get(f"/api/rooms/{self.code}/").json()
        self.assertFalse(state["is_playing"])
        self.assertAlmostEqual(state["position"], 42, places=2)

    def test_resume_continues_from_paused_position(self):
        start = timezone.now()
        with mock.patch("django.utils.timezone.now", return_value=start):
            self.host("seek", seconds=30)
            self.host("play")
        with mock.patch("django.utils.timezone.now", return_value=start + timedelta(seconds=5)):
            self.assertAlmostEqual(self.client.get(f"/api/rooms/{self.code}/").json()["position"], 35, places=2)

    def test_seek_rejects_negative(self):
        self.assertEqual(self.host("seek", seconds=-3).status_code, 400)

    def test_live_position_maths(self):
        now = timezone.now()
        room = Room(is_playing=True, position=10, position_at=now - timedelta(seconds=2.5))
        self.assertAlmostEqual(room.live_position(now), 12.5)
        room.is_playing = False
        self.assertEqual(room.live_position(now), 10)

    def test_state_includes_server_time_for_clock_sync(self):
        state = services.state(self.room)
        self.assertAlmostEqual(state["server_time"], timezone.now().timestamp(), delta=2)

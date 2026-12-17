# Listen Together (React + Django)

Rooms where friends listen to the same music at the same moment. One person
creates a room and shares its six-letter code. Everyone who joins hears the
same song at the same second. The host plays, pauses, restarts and skips, and
anyone can add songs to the queue.

I designed and first built this app in February 2021 with React and Django.

_Rebuilt in 2026 with AI-assisted coding from my original February 2021 project (original code lost)._

```
frontend/   React (Vite): home page, room page, audio sync
backend/    Django REST API + Django Channels WebSockets, PostgreSQL
```

## How the sync works

Streaming the audio through the server isn't needed. Every listener's browser
plays the file itself, and they agree on **where in the song they should be**.

1. The server stores the playback state as *"at server time T, the song was at
   position P, and it is playing (or paused)"*. It never stores a ticking clock.
   The current position is `P + (now − T)` while playing, or `P` when paused
   (`Room.live_position`).
2. Every change (play, pause, seek, next, someone joining) is pushed to all
   listeners over a WebSocket, with the server's time included.
3. Browser clocks disagree by seconds, so each browser measures its offset
   from the server with ping/pong messages: offset = server time + half the
   round trip − local time. The sample with the shortest round trip wins,
   because it has the least network noise (`frontend/src/sync.js`).
4. Once a second, each browser compares where its audio is with where it
   should be. Small drift (over 80 ms) is fixed by playing 3% faster or
   slower, which you can't hear. Big drift (over 1 s) is fixed by jumping.

Other details:

- Room codes avoid look-alike characters (no `0/O` or `1/I`), so they are easy to read out.
- The host gets a secret key when creating the room. Playback controls need it
  in an `X-Host-Key` header. The key is never sent to listeners.
- Adding a track locks the room row (`SELECT ... FOR UPDATE`), so two people
  adding at once get different queue positions. A unique constraint on
  `(room, order)` backs this up.
- Browsers block autoplay with sound until the user taps something, so
  listeners who join mid-song get a "Tap to start audio" button.

## Run it

Backend, with Docker (PostgreSQL + Redis + API on port 8000):

```bash
docker compose up --build
```

Or without Docker (needs PostgreSQL running locally):

```bash
cd backend
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
createdb music
python manage.py migrate
daphne -p 8000 config.asgi:application
```

Frontend (the dev server proxies `/api` and `/ws` to the backend):

```bash
cd frontend
npm install
npm run dev
# open http://localhost:5173
```

Songs are added by URL, so use audio files you're allowed to play, such as
your own uploads or Creative Commons tracks.

## API

| Method | Path | What it does |
| --- | --- | --- |
| POST | `/api/rooms/` | `{"name"}` → `{"code", "host_key"}` |
| GET | `/api/rooms/<code>/` | Current state: track, position, queue, listeners |
| POST | `/api/rooms/<code>/tracks/` | `{"title", "url", "added_by"}` |
| POST | `/api/rooms/<code>/play/` · `pause/` · `next/` | Host only (`X-Host-Key`) |
| POST | `/api/rooms/<code>/seek/` | Host only, `{"seconds"}` |
| WS | `/ws/rooms/<code>/?name=...` | `state` pushes, and `ping` → `pong` for clock sync |

## Tests

```bash
cd backend && python manage.py test   # 16 tests, against PostgreSQL
cd frontend && npm test               # 9 tests for the sync maths
```

The backend tests cover the queue, host-only controls, the position maths
(with a frozen clock), presence and live updates over WebSockets.

## Licence

MIT

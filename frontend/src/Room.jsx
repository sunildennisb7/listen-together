import { useEffect, useRef, useState } from 'react';
import { addTrack, control } from './api';
import { bestOffset, clockSample, correction, expectedPosition } from './sync';

const now = () => Date.now() / 1000;

export default function Room({ code, listener, hostKey, onLeave }) {
  const [state, setState] = useState(null);
  const [connected, setConnected] = useState(false);
  const [needsTap, setNeedsTap] = useState(false);
  const [form, setForm] = useState({ title: '', url: '' });
  const [error, setError] = useState('');
  const audio = useRef(null);
  const samples = useRef([]);
  const stateRef = useRef(null);
  const isHost = Boolean(hostKey);

  // WebSocket: room state pushes and clock-sync pings.
  useEffect(() => {
    const proto = location.protocol === 'https:' ? 'wss' : 'ws';
    const ws = new WebSocket(`${proto}://${location.host}/ws/rooms/${code}/?name=${encodeURIComponent(listener)}`);
    let pinger;
    ws.onopen = () => {
      setConnected(true);
      // A burst of pings first for a good offset, then one every 15 seconds.
      let sent = 0;
      const ping = () => {
        ws.send(JSON.stringify({ type: 'ping', client_time: now() }));
        sent += 1;
        pinger = setTimeout(ping, sent < 5 ? 500 : 15000);
      };
      ping();
    };
    ws.onclose = () => setConnected(false);
    ws.onmessage = (e) => {
      const msg = JSON.parse(e.data);
      if (msg.type === 'state') {
        stateRef.current = msg.state;
        setState(msg.state);
      } else if (msg.type === 'pong') {
        samples.current = [...samples.current.slice(-9), clockSample(msg.client_time, msg.server_time, now())];
      }
    };
    return () => {
      clearTimeout(pinger);
      ws.close();
    };
  }, [code, listener]);

  // Keep the <audio> element on the shared timeline.
  useEffect(() => {
    const el = audio.current;
    if (!el || !state) return;
    if (!state.track) {
      el.pause();
      return;
    }
    if (el.dataset.trackId !== String(state.track.id)) {
      el.src = state.track.url;
      el.dataset.trackId = String(state.track.id);
    }
    const target = expectedPosition(state, now(), bestOffset(samples.current));
    if (!state.is_playing) {
      el.pause();
      el.currentTime = target;
      return;
    }
    if (el.paused || Math.abs(el.currentTime - target) > 0.3) el.currentTime = target;
    el.play().then(() => setNeedsTap(false)).catch(() => setNeedsTap(true));
  }, [state]);

  // Every second, nudge playback back in line if it has drifted.
  useEffect(() => {
    const timer = setInterval(() => {
      const el = audio.current;
      const s = stateRef.current;
      if (!el || !s || !s.is_playing || el.paused) return;
      const fix = correction(el.currentTime, expectedPosition(s, now(), bestOffset(samples.current)));
      if (fix.seekTo !== null) el.currentTime = fix.seekTo;
      el.playbackRate = fix.rate;
    }, 1000);
    return () => clearInterval(timer);
  }, []);

  async function run(fn) {
    setError('');
    try {
      await fn();
    } catch (err) {
      setError(err.message);
    }
  }

  const add = (e) => {
    e.preventDefault();
    run(async () => {
      await addTrack(code, { ...form, added_by: listener });
      setForm({ title: '', url: '' });
    });
  };

  const host = (action, body) => run(() => control(code, action, hostKey, body));

  return (
    <main className="room">
      <header>
        <button className="link" onClick={onLeave}>‹ Leave</button>
        <div>
          <h1>{state?.name ?? 'Loading…'}</h1>
          <p className="muted">Room code <strong>{code}</strong> · {connected ? 'connected' : 'reconnecting…'}</p>
        </div>
      </header>

      <section className="card now">
        <p className="muted">Now playing</p>
        <h2>{state?.track?.title ?? 'Nothing yet. Add a song below.'}</h2>
        {state?.track && <p className="muted">added by {state.track.added_by}</p>}
        <audio ref={audio} onEnded={() => isHost && host('next')} />
        {needsTap && <button onClick={() => audio.current.play().then(() => setNeedsTap(false))}>Tap to start audio</button>}
        {isHost ? (
          <div className="controls">
            {state?.is_playing
              ? <button onClick={() => host('pause')}>Pause</button>
              : <button onClick={() => host('play')} disabled={!state?.track}>Play</button>}
            <button onClick={() => host('seek', { seconds: 0 })} disabled={!state?.track}>Restart</button>
            <button onClick={() => host('next')} disabled={!state?.track}>Next</button>
          </div>
        ) : (
          <p className="muted">The host controls playback.</p>
        )}
      </section>

      <section className="card">
        <h3>Up next</h3>
        {state?.queue.length ? (
          <ol>{state.queue.map((t) => <li key={t.id}>{t.title} <span className="muted">· {t.added_by}</span></li>)}</ol>
        ) : <p className="muted">The queue is empty.</p>}
        <form className="add" onSubmit={add}>
          <input placeholder="Song title" value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} required />
          <input placeholder="Audio URL (mp3)" type="url" value={form.url} onChange={(e) => setForm({ ...form, url: e.target.value })} required />
          <button>Add</button>
        </form>
      </section>

      <section className="card">
        <h3>Listening ({state?.listeners.length ?? 0})</h3>
        <p>{state?.listeners.join(', ')}</p>
      </section>

      {error && <p className="error">{error}</p>}
    </main>
  );
}

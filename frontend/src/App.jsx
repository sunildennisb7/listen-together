import { useState } from 'react';
import { createRoom, getRoom } from './api';
import Room from './Room';

const hostKeyFor = (code) => localStorage.getItem(`host-key:${code}`);

export default function App() {
  const [name, setName] = useState(localStorage.getItem('listener-name') || '');
  const [roomName, setRoomName] = useState('');
  const [code, setCode] = useState('');
  const [joined, setJoined] = useState(null);
  const [error, setError] = useState('');

  function remember() {
    localStorage.setItem('listener-name', name.trim());
  }

  async function create(e) {
    e.preventDefault();
    setError('');
    try {
      const room = await createRoom(roomName.trim());
      localStorage.setItem(`host-key:${room.code}`, room.host_key);
      remember();
      setJoined(room.code);
    } catch (err) {
      setError(err.message);
    }
  }

  async function join(e) {
    e.preventDefault();
    setError('');
    try {
      const room = await getRoom(code.trim().toUpperCase());
      remember();
      setJoined(room.code);
    } catch {
      setError('No room with that code.');
    }
  }

  if (joined) {
    return <Room code={joined} listener={name.trim() || 'Guest'} hostKey={hostKeyFor(joined)} onLeave={() => setJoined(null)} />;
  }

  return (
    <main className="home">
      <h1>Listen Together</h1>
      <p className="muted">Make a room, share the code and hear the same song at the same moment.</p>
      <label>Your name <input value={name} onChange={(e) => setName(e.target.value)} maxLength={40} required /></label>
      <div className="cards">
        <form className="card" onSubmit={create}>
          <h2>Start a room</h2>
          <input placeholder="Room name" value={roomName} onChange={(e) => setRoomName(e.target.value)} maxLength={60} required />
          <button disabled={!name.trim()}>Create</button>
        </form>
        <form className="card" onSubmit={join}>
          <h2>Join a room</h2>
          <input placeholder="Code, e.g. K7PQ2M" value={code} onChange={(e) => setCode(e.target.value)} maxLength={6} required />
          <button disabled={!name.trim()}>Join</button>
        </form>
      </div>
      {error && <p className="error">{error}</p>}
    </main>
  );
}

// Keeping every listener on the same second of the song.
//
// The server sends: position (seconds) at server_time (unix seconds), and
// whether it is playing. Each browser's clock is a little different, so we
// measure the offset between our clock and the server's with ping/pong, then
// work out where the song should be right now.

// One ping/pong sample. Assumes the reply took half the round trip to arrive.
export function clockSample(sentAt, serverTime, receivedAt) {
  const roundTrip = receivedAt - sentAt;
  return { offset: serverTime + roundTrip / 2 - receivedAt, roundTrip };
}

// Trust the sample with the shortest round trip: it has the least network noise.
export function bestOffset(samples) {
  if (samples.length === 0) return 0;
  return samples.reduce((best, s) => (s.roundTrip < best.roundTrip ? s : best)).offset;
}

export function expectedPosition(state, localNow, offset) {
  if (!state.is_playing) return state.position;
  const serverNow = localNow + offset;
  return Math.max(0, state.position + (serverNow - state.server_time));
}

// Small drift is corrected by nudging the speed; big drift by jumping.
export function correction(actual, expected) {
  const drift = actual - expected;
  if (Math.abs(drift) > 1) return { seekTo: expected, rate: 1 };
  if (Math.abs(drift) > 0.08) return { seekTo: null, rate: drift > 0 ? 0.97 : 1.03 };
  return { seekTo: null, rate: 1 };
}

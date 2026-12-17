async function call(path, { method = 'GET', body, hostKey } = {}) {
  const res = await fetch(`/api${path}`, {
    method,
    headers: { 'Content-Type': 'application/json', ...(hostKey ? { 'X-Host-Key': hostKey } : {}) },
    body: body ? JSON.stringify(body) : undefined,
  });
  const data = await res.json().catch(() => ({}));
  if (!res.ok) throw new Error(data.detail || Object.values(data).flat().join(' ') || 'Something went wrong');
  return data;
}

export const createRoom = (name) => call('/rooms/', { method: 'POST', body: { name } });
export const getRoom = (code) => call(`/rooms/${code}/`);
export const addTrack = (code, track) => call(`/rooms/${code}/tracks/`, { method: 'POST', body: track });
export const control = (code, action, hostKey, body) =>
  call(`/rooms/${code}/${action}/`, { method: 'POST', hostKey, body });

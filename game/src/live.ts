// 即時推播 (owner 12-02): one WebSocket per open game for player and game updates. The server sends a short hint
// {kind, data}; a page that cares reads its data again through the API. listen(kind, fn) returns the stop function.
// Opens on the first listen(); reconnects with a growing pause (1 s .. 30 s); a ping every 25 s keeps the line open
// through Cloudflare. After a reconnect every listener runs once: hints sent while the line was down are not lost.
// Closed with 4409 (a newer game of this player took over, or the account was closed): no reconnect.
import { API } from './config';
import { playerApi } from './api';

type Fn = (data: Record<string, unknown>) => void;
const subs = new Map<string, Set<Fn>>();                              // kind -> listeners
let started = false;                                                  // opened on the first listen()
let wait = 1000;                                                      // pause before the next try (ms)
let dropped = false;                                                  // the line was down: catch up after it opens

const url = (t: string) => {                                          // ws(s)://<same host>/api/v1/player/live?ticket=...
  const base = API || `${globalThis.location?.protocol}//${globalThis.location?.host}`;   // web: same origin
  return `${base.replace(/^http/, 'ws')}/api/v1/player/live?ticket=${encodeURIComponent(t)}`;
};

async function open() {
  try {
    const { ticket } = await playerApi<{ ticket: string }>('/api/v1/player/live/ticket', { method: 'POST' });   // LINE token checked here
    const ws = new WebSocket(url(ticket));
    let ping: ReturnType<typeof setInterval> | null = null;
    ws.onopen = () => {
      wait = 1000;
      ping = setInterval(() => ws.readyState === 1 && ws.send('ping'), 25000);   // heartbeat
      if (dropped) { dropped = false; subs.forEach((s) => s.forEach((f) => f({}))); }   // read everything again once
    };
    ws.onmessage = (e) => {
      try { const m = JSON.parse(String(e.data)); subs.get(m.kind)?.forEach((f) => f(m.data ?? {})); } catch { /* not ours */ }
    };
    ws.onclose = (e) => { if (ping) clearInterval(ping); dropped = true; if (e.code !== 4409) retry(); };   // onerror is followed by onclose; 4409: replaced, stay quiet
  } catch { dropped = true; retry(); }                                // no ticket (offline, signed out): try later
}

function retry() { setTimeout(open, wait); wait = Math.min(wait * 2, 30000); }

export function listen(kind: string, fn: Fn): () => void {
  if (!started) { started = true; open(); }
  if (!subs.has(kind)) subs.set(kind, new Set());
  subs.get(kind)!.add(fn);
  return () => { subs.get(kind)?.delete(fn); };                       // for useEffect cleanup
}

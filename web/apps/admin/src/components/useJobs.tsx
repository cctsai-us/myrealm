'use client';
// Progress of the render jobs one click queued (owner 11-29): counted by job id (POST /maids/render/status {ids}),
// checked every 10 s, kept in this browser's localStorage so a refresh shows it again.
import { useCallback, useEffect, useRef, useState } from 'react';
import { api } from '@/lib/api';

export type Batch = { ids: string[]; at: number; left: number; ahead: Ahead; failed: number; running: boolean; runningN?: number; queuedN?: number };
export type Ahead = { maid: number; custom: number };   // others' jobs before ours, by tab
type Status = { total: number; left: number; ahead: Ahead; running: boolean; failed: number; running_n?: number; queued_n?: number };

export function useJobs(key: string, onChange: () => void, onDone: (done: number, failed: number) => void) {
  const store = `mym8.jobs.${key}`;                                  // one batch per kind of button
  const [b, setB] = useState<Batch | null>(null);
  const cb = useRef({ onChange, onDone }); cb.current = { onChange, onDone };   // latest callbacks without re-polling
  const keep = useCallback((x: Batch | null) => { setB(x); if (x) localStorage.setItem(store, JSON.stringify(x)); else localStorage.removeItem(store); }, [store]);
  useEffect(() => { const s = localStorage.getItem(store); if (s) setB(JSON.parse(s)); }, [store]);   // a refresh picks it up again
  const check = useCallback(async (x: Batch) => {
    const st = await api<Status>('/maids/render/status', { method: 'POST', body: JSON.stringify({ ids: x.ids }) });
    if (st.left === 0) { keep(null); cb.current.onChange(); cb.current.onDone(st.total - st.failed, st.failed); return; }
    if (st.left !== x.left) cb.current.onChange();                   // a job finished: show its pictures
    keep({ ...x, left: st.left, ahead: st.ahead, failed: st.failed, running: st.running, runningN: st.running_n, queuedN: st.queued_n });
  }, [keep]);
  useEffect(() => {
    if (!b) return;
    const id = setInterval(() => { check(b).catch(() => {}); }, 10000);   // every 10 s (owner 11-29); a missed check waits for the next
    return () => clearInterval(id);
  }, [b, check]);
  const start = useCallback((ids: string[]) => {                     // right after the POST that queued them
    const x = { ids, at: Date.now(), left: ids.length, ahead: { maid: 0, custom: 0 }, failed: 0, running: false };
    keep(ids.length ? x : null); if (ids.length) check(x).catch(() => {});
  }, [keep, check]);
  return { batch: b, start };
}

export function JobBar({ b, label }: { b: Batch; label: (done: number, total: number, ahead: Ahead, failed: number, b: Batch) => string }) {
  const total = b.ids.length; const done = total - b.left;
  return (
    <div className="flex items-center gap-2">
      <div className="h-2 w-40 overflow-hidden rounded bg-slate-200"><div className="h-full bg-sky-600 transition-all" style={{ width: `${(done / total) * 100}%` }} /></div>
      <span className="text-slate-600">{label(done, total, typeof b.ahead === 'number' ? { maid: b.ahead, custom: 0 } : b.ahead, b.failed, b)}</span>
    </div>
  );
}

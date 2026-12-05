'use client';
// One player (owner 11-29): profile, PBL (points + ledger, badges, leaderboard places), slot totals, the action log
// (every logged action, filter by kind, load older), and admin actions (status, give / take points) — each with a
// reason, logged with who did it.
import { useCallback, useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import MaidHistory from '@/components/players/MaidHistory';   // 女僕履歷 (owner 12-05)

type Player = { id: string; display_name: string | null; status: string; locale: string; joined_at: number; last_active_at: number | null;
                notify_push: boolean; consents: Record<string, { version: string; granted: boolean; at: number }> };
type Pt = { kind: string; name: string; balance: number };
type Badge = { key: string; name: string; earned: boolean; earned_at: number | null };
type Board = { key: string; name: string; period: string; period_key: string; me: { rank: number; score: number } | null; size: number };
type Txn = { id: string; kind: string; delta: number; balance_after: number; reason: string; at: number };
type Log = { id: string; kind: string; at: number; detail: Record<string, unknown> };
type Slot = { spins: number; spins_used: number; paid: Record<string, number>; spins_granted: number; first_at: number | null; last_at: number | null };
const when = (ms: number | null | undefined) => (ms ? new Date(ms).toLocaleString() : '—');
const card = 'rounded border bg-white p-3';

export default function PlayerPage() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations('player');
  const [p, setP] = useState<Player | null>(null);
  const [pbl, setPbl] = useState<{ points: Pt[]; badges: Badge[]; leaderboards: Board[] } | null>(null);
  const [slot, setSlot] = useState<Slot | null>(null);
  const [ledger, setLedger] = useState<Txn[]>([]); const [ledNext, setLedNext] = useState<number | null>(null); const [ledKind, setLedKind] = useState('');
  const [logs, setLogs] = useState<Log[]>([]); const [logNext, setLogNext] = useState<number | null>(null); const [logKind, setLogKind] = useState('');
  const [kinds, setKinds] = useState<{ kind: string; count: number }[]>([]);
  const [msg, setMsg] = useState('');
  const [adj, setAdj] = useState({ kind: 'spin', delta: 0, reason: '' });
  const [st, setSt] = useState({ status: 'active', reason: '' });

  const loadTop = useCallback(() => {
    api<Player>(`/players/${id}`).then((x) => { setP(x); setSt((s) => ({ ...s, status: x.status })); }).catch((e) => setMsg(e.message));
    api<typeof pbl>(`/players/${id}/pbl`).then(setPbl).catch((e) => setMsg(e.message));
    api<Slot>(`/players/${id}/slot`).then(setSlot).catch(() => {});
  }, [id]);
  const loadLedger = useCallback((more = false) => {
    const q = new URLSearchParams({ limit: '50' }); if (ledKind) q.set('kind', ledKind); if (more && ledNext) q.set('before', String(ledNext));
    api<{ rows: Txn[]; next_before: number | null }>(`/players/${id}/ledger?${q}`).then((r) => { setLedger((x) => (more ? [...x, ...r.rows] : r.rows)); setLedNext(r.next_before); });
  }, [id, ledKind, ledNext]);
  const loadLog = useCallback((more = false) => {
    const q = new URLSearchParams({ limit: '50' }); if (logKind) q.set('kind', logKind); if (more && logNext) q.set('before', String(logNext));
    api<{ rows: Log[]; next_before: number | null; kinds: { kind: string; count: number }[] }>(`/players/${id}/log?${q}`)
      .then((r) => { setLogs((x) => (more ? [...x, ...r.rows] : r.rows)); setLogNext(r.next_before); setKinds(r.kinds); });
  }, [id, logKind, logNext]);
  useEffect(() => { loadTop(); }, [loadTop]);
  useEffect(() => { loadLedger(); }, [id, ledKind]);   // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => { loadLog(); }, [id, logKind]);      // eslint-disable-line react-hooks/exhaustive-deps

  const doAdjust = async () => {
    try { await api(`/players/${id}/points`, { method: 'POST', body: JSON.stringify(adj) }); setMsg(t('done')); setAdj({ ...adj, delta: 0, reason: '' }); loadTop(); loadLedger(); loadLog(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const doStatus = async () => {
    try { await api(`/players/${id}/status`, { method: 'PUT', body: JSON.stringify(st) }); setMsg(t('done')); setSt({ ...st, reason: '' }); loadTop(); loadLog(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const summary = (l: Log) => {                                       // one line per log row
    const d = l.detail as Record<string, any>;                       // eslint-disable-line @typescript-eslint/no-explicit-any
    if (l.kind === 'slot_spin') return `x${d.bet} · ${(d.reels ?? []).join(' ')} · ${(d.rewards ?? []).map((r: any) => `+${r.amount} ${r.kind}`).join(', ')} → ${d.balances?.coin ?? ''} / ${d.balances?.spin ?? ''} · ${d.os ?? ''}${d.retry ? ' · retry' : ''}`;   // eslint-disable-line @typescript-eslint/no-explicit-any
    if (l.kind === 'slot_refused') return `x${d.bet} · ${d.code}`;
    if (l.kind === 'slot_refill') return `+${d.spins} → ${d.now}`;
    if (l.kind === 'admin_status') return `${d.from} → ${d.to} · ${d.reason} · ${d.by}`;
    if (l.kind === 'admin_points') return `${d.delta > 0 ? '+' : ''}${d.delta} ${d.kind} → ${d.balance_after} · ${d.reason} · ${d.by}`;
    return JSON.stringify(d).slice(0, 160);
  };
  if (!p) return <div className="text-sm">{msg || '…'}</div>;

  return (
    <div className="space-y-3 text-sm">
      <Breadcrumbs extra={[{ label: p.display_name || p.id }]} />
      {msg && <div className="rounded bg-slate-100 p-2">{msg}</div>}
      <div className="flex flex-wrap gap-3">
        <div className={card}>                                          {/* profile */}
          <h2 className="mb-1 font-bold">{t('profile')}</h2>
          <div>{p.display_name} · <span className="font-mono text-xs">{p.id}</span></div>
          <div>{t('status')}：{t(`st.${p.status}`)} · {t('locale')}：{p.locale} · {t('push')}：{p.notify_push ? '✓' : '✕'}</div>
          <div>{t('joined')}：{when(p.joined_at)} · {t('lastActive')}：{when(p.last_active_at)}</div>
          <div>{t('consents')}：{Object.entries(p.consents || {}).map(([k, v]) => `${k} ${v.granted ? '✓' : '✕'} v${v.version}`).join('、') || '—'}</div>
        </div>
        {slot && <div className={card}>                                  {/* slot totals */}
          <h2 className="mb-1 font-bold">{t('slot')}</h2>
          <div>{t('spins')}：{slot.spins} · {t('spinsUsed')}：{slot.spins_used} · {t('granted')}：{slot.spins_granted}</div>
          <div>{t('paid')}：{Object.entries(slot.paid).map(([k, v]) => `${k} ${v.toLocaleString()}`).join('、') || '—'}</div>
          <div>{t('first')}：{when(slot.first_at)} · {t('last')}：{when(slot.last_at)}</div>
        </div>}
      </div>

      {pbl && <div className="flex flex-wrap gap-3">
        <div className={card}>                                          {/* P */}
          <h2 className="mb-1 font-bold">{t('points')}</h2>
          <table className="w-fit"><tbody>{pbl.points.map((x) => <tr key={x.kind}><td className="pr-4">{x.name}</td><td className="pr-2 font-mono text-xs text-slate-400">{x.kind}</td><td className="text-right font-mono">{x.balance.toLocaleString()}</td></tr>)}</tbody></table>
        </div>
        <div className={card}>                                          {/* B */}
          <h2 className="mb-1 font-bold">{t('badges')}</h2>
          {pbl.badges.map((b) => <div key={b.key}>{b.earned ? '🏅' : '▫️'} {b.name}{b.earned ? ` · ${when(b.earned_at)}` : ''}</div>)}
        </div>
        <div className={card}>                                          {/* L */}
          <h2 className="mb-1 font-bold">{t('boards')}</h2>
          {pbl.leaderboards.map((b) => <div key={b.key}>{b.name}（{b.period_key}）：{b.me ? t('rank', { r: b.me.rank, s: b.me.score.toLocaleString() }) : t('unranked')}</div>)}
          {!pbl.leaderboards.length && '—'}
        </div>
      </div>}

      <div className="flex flex-wrap gap-3">                            {/* admin actions */}
        <div className={card}>
          <h2 className="mb-1 font-bold">{t('adjust')}</h2>
          <select className="rounded border px-1" value={adj.kind} onChange={(e) => setAdj({ ...adj, kind: e.target.value })}>{pbl?.points.map((x) => <option key={x.kind} value={x.kind}>{x.name}</option>)}</select>
          <input type="number" className="ml-2 w-24 rounded border px-1" value={adj.delta} onChange={(e) => setAdj({ ...adj, delta: +e.target.value })} />
          <input className="ml-2 w-56 rounded border px-1" placeholder={t('reason')} value={adj.reason} onChange={(e) => setAdj({ ...adj, reason: e.target.value })} />
          <button disabled={!adj.delta || !adj.reason.trim()} onClick={doAdjust} className="ml-2 rounded bg-slate-800 px-3 text-white disabled:opacity-40">{t('apply')}</button>
        </div>
        <div className={card}>
          <h2 className="mb-1 font-bold">{t('setStatus')}</h2>
          <select className="rounded border px-1" value={st.status} onChange={(e) => setSt({ ...st, status: e.target.value })}>{['active', 'suspended', 'left'].map((s) => <option key={s} value={s}>{t(`st.${s}`)}</option>)}</select>
          <input className="ml-2 w-56 rounded border px-1" placeholder={t('reason')} value={st.reason} onChange={(e) => setSt({ ...st, reason: e.target.value })} />
          <button disabled={!st.reason.trim() || st.status === p.status} onClick={doStatus} className="ml-2 rounded bg-rose-700 px-3 text-white disabled:opacity-40">{t('apply')}</button>
        </div>
      </div>

      <MaidHistory playerId={id} />                                     {/* 女僕履歷 (owner 12-05) */}

      <div className={card}>                                             {/* action log */}
        <div className="mb-2 flex items-center gap-2"><h2 className="font-bold">{t('log')}</h2>
          <select className="rounded border px-1" value={logKind} onChange={(e) => setLogKind(e.target.value)}>
            <option value="">{t('allKinds')}</option>{kinds.map((k) => <option key={k.kind} value={k.kind}>{k.kind}（{k.count}）</option>)}</select></div>
        <table className="w-fit"><tbody>{logs.map((l) => <tr key={l.id} className="border-t"><td className="whitespace-nowrap pr-3 text-slate-500">{when(l.at)}</td><td className="pr-3 font-mono text-xs">{l.kind}</td><td>{summary(l)}</td></tr>)}</tbody></table>
        {logNext && <button onClick={() => loadLog(true)} className="mt-2 rounded border px-3">{t('more')}</button>}
      </div>

      <div className={card}>                                             {/* ledger */}
        <div className="mb-2 flex items-center gap-2"><h2 className="font-bold">{t('ledger')}</h2>
          <select className="rounded border px-1" value={ledKind} onChange={(e) => setLedKind(e.target.value)}>
            <option value="">{t('allKinds')}</option>{pbl?.points.map((x) => <option key={x.kind} value={x.kind}>{x.name}</option>)}</select></div>
        <table className="w-fit"><thead className="text-left text-slate-500"><tr><th className="pr-3">{t('time')}</th><th className="pr-3">{t('kind')}</th><th className="pr-3 text-right">{t('delta')}</th><th className="pr-3 text-right">{t('after')}</th><th>{t('reasonCol')}</th></tr></thead>
          <tbody>{ledger.map((x) => <tr key={x.id} className="border-t"><td className="whitespace-nowrap pr-3 text-slate-500">{when(x.at)}</td><td className="pr-3">{x.kind}</td>
            <td className={`pr-3 text-right font-mono ${x.delta < 0 ? 'text-rose-700' : 'text-emerald-700'}`}>{x.delta > 0 ? '+' : ''}{x.delta.toLocaleString()}</td><td className="pr-3 text-right font-mono">{x.balance_after.toLocaleString()}</td><td>{x.reason}</td></tr>)}</tbody></table>
        {ledNext && <button onClick={() => loadLedger(true)} className="mt-2 rounded border px-3">{t('more')}</button>}
      </div>
    </div>
  );
}

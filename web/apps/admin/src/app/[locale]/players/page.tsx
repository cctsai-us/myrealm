'use client';
// 玩家 (owner 11-29): every player with status, sign-in, play (coins, spins, slot totals, last device); search, status
// filter, sort by any column, paging. A row opens the player's details (next step).
import Link from 'next/link';
import { useEffect, useMemo, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import Pager, { usePageSize } from '@/components/Pager';            // paging (setting admin_page_size)
import StarterPicker from '@/components/StarterPicker';             // 分配非時代女僕 (owner 12-02)

type P = { id: string; display_name: string | null; provider: string | null; status: string; joined_at: number;
           last_active_at: number | null; last_seen_at: number | null; coins: number; spins_left: number;
           slot_spins: number; slot_coins: number; slot_last_at: number | null; device: string | null;
           starters: { era: string; name: Record<string, string> | null; count: number }[];   // era_name (X) column
           tester_since: number | null };                            // 測試員: ticked at (ms), null = normal
const COLS = ['display_name', 'status', 'provider', 'joined_at', 'last_seen_at', 'coins', 'spins_left', 'slot_spins', 'slot_coins', 'device'] as const;
const when = (ms: number | null) => (ms ? new Date(ms).toLocaleString() : '—');

export default function PlayersPage() {
  const t = useTranslations('players');
  const locale = useLocale();
  const [rows, setRows] = useState<P[]>([]);
  const [total, setTotal] = useState(0);
  const [q, setQ] = useState('');
  const [status, setStatus] = useState('');
  const [page, setPage] = useState(0);
  const [sort, setSort] = useState<{ k: (typeof COLS)[number]; d: 1 | -1 }>({ k: 'last_seen_at', d: -1 });
  const [err, setErr] = useState('');
  const PAGE = usePageSize();
  const [pick, setPick] = useState<{ id: string; era?: string } | null>(null);   // the open picker
  const [reload, setReload] = useState(0);                            // bumped after a save: the list reloads
  const lang = locale.replace('-', '_').toLowerCase();               // zh-TW -> zh_tw
  const nm = (n: Record<string, string> | null) => (n && (n[lang] || n.zh_tw || n.zh || n.en)) || '';   // era names today are {zh} only

  useEffect(() => {
    const p = new URLSearchParams({ limit: String(PAGE), offset: String(page * PAGE) });
    if (q.trim()) p.set('q', q.trim());
    if (status) p.set('status', status);
    api<{ total: number; players: P[] }>(`/players?${p}`).then((r) => { setRows(r.players); setTotal(r.total); setErr(''); }).catch((e) => setErr(e.message));
  }, [q, status, page, PAGE, reload]);

  const shown = useMemo(() => [...rows].sort((a, b) => {
    const x = a[sort.k] ?? '', y = b[sort.k] ?? '';
    return (x > y ? 1 : x < y ? -1 : 0) * sort.d;
  }), [rows, sort]);
  const head = (k: (typeof COLS)[number]) => (
    <th key={k} className="cursor-pointer select-none border-b p-2" onClick={() => setSort((s) => ({ k, d: s.k === k ? (-s.d as 1 | -1) : -1 }))}>
      {t(`col.${k}`)}{sort.k === k ? (sort.d === 1 ? ' ▲' : ' ▼') : ''}</th>);
  const num = (n: number) => n.toLocaleString();
  const tester = async (id: string, on: boolean) => {                // tick = from now (spin 1 again), untick = normal
    try { await api(`/players/${id}/tester`, { method: 'PUT', body: JSON.stringify({ on }) }); setReload((n) => n + 1); }
    catch (e) { setErr((e as Error).message); }
  };

  return (
    <div className="space-y-3 text-sm">
      <Breadcrumbs items={[{ label: t('title') }]} />
      <div className="flex items-center gap-2">
        <input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder={t('search')} className="w-72 rounded border px-2 py-1" />
        <select value={status} onChange={(e) => { setStatus(e.target.value); setPage(0); }} className="rounded border px-2 py-1">
          <option value="">{t('all')}</option>{['active', 'suspended', 'left'].map((s) => <option key={s} value={s}>{t(`status.${s}`)}</option>)}</select>
        <span className="text-slate-500">{t('total', { n: total })}</span>
      </div>
      {err && <div className="rounded bg-red-50 p-2 text-red-700">{err}</div>}
      <table className="w-fit bg-white">
        <thead className="text-left text-slate-500"><tr>{COLS.slice(0, 1).map(head)}<th className="border-b p-2">{t('col_tester')}</th><th className="border-b p-2">{t('col_starters')}</th>{COLS.slice(1).map(head)}</tr></thead>
        <tbody>{shown.map((p) => (
          <tr key={p.id} className="border-b hover:bg-slate-50">
            <td className="p-2"><Link href={`/${locale}/players/${p.id}`} className="text-sky-700 underline">{p.display_name || '—'}</Link>
              <div className="font-mono text-[10px] text-slate-400">{p.id}</div></td>
            <td className="p-2 text-center" title={p.tester_since ? when(p.tester_since) : ''}>{/* 測試員: hover = since when */}
              <input type="checkbox" checked={!!p.tester_since} onChange={(e) => tester(p.id, e.target.checked)} /></td>
            <td className="whitespace-nowrap p-2">{/* 非時代女僕: era_name (X) opens the list; 分配女僕 starts with the era */}
              {p.starters.map((s) => <button key={s.era} className="mr-2 text-sky-700 hover:underline" onClick={() => setPick({ id: p.id, era: s.era })}>{nm(s.name)} ({s.count})</button>)}
              <button className="rounded border px-2 py-0.5 text-xs" onClick={() => setPick({ id: p.id })}>{t('assign')}</button></td>
            <td className="p-2">{t(`status.${p.status}`)}</td>
            <td className="p-2">{p.provider ?? t('adminMade')}</td>
            <td className="p-2">{when(p.joined_at)}</td>
            <td className="p-2">{when(p.last_seen_at ?? p.last_active_at)}</td>
            <td className="p-2 text-right font-mono">{num(p.coins)}</td>
            <td className="p-2 text-right font-mono">{num(p.spins_left)}</td>
            <td className="p-2 text-right font-mono">{num(p.slot_spins)}</td>
            <td className="p-2 text-right font-mono">{num(p.slot_coins)}</td>
            <td className="p-2">{p.device ?? '—'}</td>
          </tr>))}</tbody>
      </table>
      <Pager page={page} size={PAGE} total={total} onPage={setPage} />
      {pick && <StarterPicker playerId={pick.id} era0={pick.era} onClose={(ch) => { setPick(null); if (ch) setReload((n) => n + 1); }} />}
    </div>
  );
}

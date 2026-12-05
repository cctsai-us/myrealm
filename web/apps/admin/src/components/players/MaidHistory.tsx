'use client';
// 女僕履歷 (owner 12-05): every maid this player has or had (level, four stats, totals), and for the picked maid every
// thing that happened to her — joined, sortie / raid and results, attacked, class, level up, wages, left, regen —
// newest first, filter by kind, load older. Data: GET /players/{id}/maids, GET /players/{id}/maids/{maid}/log.
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';

const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;             // her four stats, in this order
type Snap = { level: number } & Partial<Record<(typeof STATS)[number], number | null>>;  // level + four stats
type Tally = { n?: Record<string, number>; sum?: Record<string, number>; last?: Record<string, number> };
type MaidRow = { maid_id: string; name: Record<string, string>; now: Snap; hired_at: number | null; left_at: number | null; tally: Tally };
type Row = { id: string; kind: string; data: Record<string, unknown>; before: Snap | null; after: Snap | null; ref: string | null; at: number };
type Hist = { rows: Row[]; counts: Record<string, number>; kinds: string[]; tally: Tally; now: Snap | null };
const when = (ms: number | null | undefined) => (ms ? new Date(ms).toLocaleString() : '—');
const nameOf = (n: Record<string, string>, loc: string) => n[loc.replace('-', '_').toLowerCase()] || n.zh_tw || n.en || '';

export default function MaidHistory({ playerId }: { playerId: string }) {
  const t = useTranslations('maidLog'), loc = useLocale();
  const [maids, setMaids] = useState<MaidRow[]>([]);                 // every maid she has / had
  const [pick, setPick] = useState('');                              // the maid shown below
  const [kind, setKind] = useState('');                              // filter ('' = all)
  const [h, setH] = useState<Hist | null>(null);                     // her history
  const [more, setMore] = useState(true);                            // older rows may exist
  useEffect(() => { api<MaidRow[]>(`/players/${playerId}/maids`).then((m) => { setMaids(m); if (m.length) setPick(m[0].maid_id); }).catch(() => {}); }, [playerId]);
  const load = (older: boolean) => {
    const q = new URLSearchParams({ limit: '50' }); if (kind) q.set('kind', kind);
    if (older && h?.rows.length) q.set('before', String(h.rows[h.rows.length - 1].at));
    api<Hist>(`/players/${playerId}/maids/${pick}/log?${q}`).then((x) => { setH(older && h ? { ...x, rows: [...h.rows, ...x.rows] } : x); setMore(x.rows.length === 50); });
  };
  useEffect(() => { if (pick) load(false); }, [pick, kind]);          // eslint-disable-line react-hooks/exhaustive-deps
  const n = (tl: Tally, k: string) => tl.n?.[k] ?? 0;                // a count in her totals
  const diff = (r: Row) => STATS.concat([]).filter((s) => r.before && r.after && r.before[s] !== r.after[s])   // only what changed
    .map((s) => `${t(`stat.${s}`)} ${r.before?.[s] ?? '—'}→${r.after?.[s] ?? '—'}`).concat(r.before && r.after && r.before.level !== r.after.level ? [`Lv ${r.before.level}→${r.after.level}`] : []).join('、');
  const what = (r: Row) => {                                         // one line: the fields of this kind, in words
    const d = r.data as Record<string, any>;                         // eslint-disable-line @typescript-eslint/no-explicit-any
    const won = d.won === undefined ? '' : d.won ? t('won') : t('lost');
    switch (r.kind) {
      case 'joined': return `${t(`how.${d.how}`)}${d.era ? ` · ${d.era}` : ''}`;
      case 'sortie': return `${d.attack ? 'Attack' : 'Event'} · ${d.era ?? ''} ${d.event ?? ''} · ${t('fee')} ${d.fee ?? 0} · ${t('foe')} ${d.foe?.name ?? d.foe?.owner ?? ''}`;
      case 'sortie_result': return `${won} · ${t('foe')} ${d.foe ?? ''}${d.attack ? ' · Attack' : ''}`;
      case 'attacked': return `${won} · ${t('attacker')} ${d.foe ?? ''}`;
      case 'raid': return `${t('fee')} ${d.fee ?? 0} · ${t('victim')} ${d.victim ?? ''}`;
      case 'raid_result': return `${t('stolen')} ${d.stolen ?? 0}`;
      case 'class_start': return `Lv.${d.lv} · ${t(`stat.${d.stat}`)} · ${t('nth', { n: d.n })} · ${t('fee')} ${d.fee} · ${d.hours} h · ${t('until')} ${when(d.until)}`;   // owner 12-05
      case 'class_skip': return `Lv.${d.lv} · ${t(`stat.${d.stat}`)} · ${t('nth', { n: d.n })} · ${t('gems')} ${d.gems}`;
      case 'class_done': return `Lv.${d.lv} · ${t(`stat.${d.stat}`)} · ${t('nth', { n: d.n })} · +${d.points}`;
      case 'level_up': return `Lv ${d.from}→${d.to}`;
      case 'wage_paid': case 'wage_unpaid': return `${d.day} · ${t('wageCol')} ${d.amount} · ${t('bonusCol')} ${d.bonus ?? 0}（N＝${d.N ?? 0}）${d.owed ? ` · ${t('owed')} ${d.owed}` : ''} · ${t('debt')} ${d.debt ?? 0} · ${t('unpaidDays')} ${d.unpaid_days}`;   // owner 12-05
      case 'debt_paid': return `${d.day} · ${d.kind === 'bonus' ? t('bonusCol') : t('wageCol')} · ${t('repaid')} ${d.amount} · ${t('debt')} ${d.debt}`;
      case 'left': return `${d.reason} · ${t('unpaidDays')} ${d.unpaid_days}`;
      case 'regen': return `${t(`stat.${d.stat}`)} +${d.delta}`;
      default: return JSON.stringify(d).slice(0, 160);
    }
  };
  const tl = maids.find((m) => m.maid_id === pick)?.tally ?? {};
  return (
    <div className="rounded border bg-white p-3">
      <h2 className="mb-2 font-bold">{t('title')}</h2>
      <table className="mb-3 w-fit">{/* every maid: now + totals; click = her history */}
        <thead className="text-left text-slate-500"><tr>
          <th className="pr-3">{t('maid')}</th><th className="pr-3">Lv</th>{STATS.map((s) => <th key={s} className="pr-3 text-right">{t(`stat.${s}`)}</th>)}
          <th className="pr-3 text-right">{t('sorties')}</th><th className="pr-3 text-right">{t('wins')}</th><th className="pr-3 text-right">{t('losses')}</th>
          <th className="pr-3 text-right">{t('attacked')}</th><th className="pr-3 text-right">{t('raids')}</th><th className="pr-3 text-right">{t('classes')}</th>
          <th className="pr-3 text-right">{t('wages')}</th><th className="pr-3">{t('hired')}</th><th>{t('leftAt')}</th></tr></thead>
        <tbody>{maids.map((m) => <tr key={m.maid_id} onClick={() => setPick(m.maid_id)}
          className={`cursor-pointer border-t ${m.maid_id === pick ? 'bg-amber-50' : ''} ${m.left_at ? 'text-slate-400' : ''}`}>
          <td className="pr-3">{nameOf(m.name, loc)} <span className="font-mono text-xs text-slate-400">{m.maid_id}</span></td><td className="pr-3">{m.now.level}</td>
          {STATS.map((s) => <td key={s} className="pr-3 text-right font-mono">{m.now[s] ?? '—'}</td>)}
          <td className="pr-3 text-right">{n(m.tally, 'sortie_result')}</td><td className="pr-3 text-right">{n(m.tally, 'sortie_result:won')}</td>
          <td className="pr-3 text-right">{n(m.tally, 'sortie_result:lost')}</td><td className="pr-3 text-right">{n(m.tally, 'attacked')}</td>
          <td className="pr-3 text-right">{n(m.tally, 'raid_result')}</td><td className="pr-3 text-right">{n(m.tally, 'class_done')}</td>
          <td className="pr-3 text-right">{(m.tally.sum?.['wage_paid.amount'] ?? 0).toLocaleString()}</td>
          <td className="whitespace-nowrap pr-3">{when(m.hired_at)}</td><td className="whitespace-nowrap">{when(m.left_at)}</td></tr>)}</tbody>
      </table>
      {!maids.length && <div className="text-slate-500">{t('none')}</div>}
      {h && <>
        <div className="mb-2 flex flex-wrap items-center gap-2">{/* filter + her totals */}
          <select className="rounded border px-1" value={kind} onChange={(e) => setKind(e.target.value)}>
            <option value="">{t('all')}</option>{h.kinds.map((k) => <option key={k} value={k}>{t(`kind.${k}`)}（{h.counts[k] ?? 0}）</option>)}</select>
          <span className="text-slate-500">{t('totals')}：{t('regenSum')} {tl.sum?.['regen.delta'] ?? 0} · {t('feeSum')} {(tl.sum?.['sortie.fee'] ?? 0).toLocaleString()} · {t('stolenSum')} {(tl.sum?.['raid_result.stolen'] ?? 0).toLocaleString()} · {t('classHours')} {tl.sum?.['class_start.hours'] ?? 0} · {t('lastSortie')} {when(tl.last?.sortie)}</span>
        </div>
        <table className="w-fit"><thead className="text-left text-slate-500"><tr><th className="pr-3">{t('time')}</th><th className="pr-3">{t('kindCol')}</th>
          <th className="pr-3">{t('what')}</th><th className="pr-3">{t('changed')}</th><th>{t('ref')}</th></tr></thead>
          <tbody>{h.rows.map((r) => <tr key={r.id} className="border-t align-top"><td className="whitespace-nowrap pr-3 text-slate-500">{when(r.at)}</td>
            <td className="whitespace-nowrap pr-3">{t(`kind.${r.kind}`)}</td><td className="pr-3">{what(r)}</td><td className="pr-3">{diff(r) || '—'}</td>
            <td className="font-mono text-xs text-slate-400">{r.ref?.slice(0, 8) ?? ''}</td></tr>)}</tbody></table>
        {!h.rows.length && <div className="text-slate-500">{t('empty')}</div>}
        {more && h.rows.length > 0 && <button onClick={() => load(true)} className="mt-2 rounded border px-3">{t('more')}</button>}
      </>}
    </div>
  );
}

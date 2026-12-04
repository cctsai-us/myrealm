'use client';
// 拉霸機 (owner 11-29): symbols (names, per-reel weights, a picture per theme), paytable (combos and rewards), spins and
// bets, and the exact odds (the table to publish). The whole setup is backend/data/global/slot.json; Save writes the
// file and the DB copy; the odds are computed by the API from what is saved.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import MediaBrowser, { MediaItem } from '@/components/MediaBrowser';
import { useSort } from '@/lib/useSort';                           // click a header to sort (owner 12-03)

type L4 = { en: string; ja: string; zh_tw: string; zh_cn: string };
type Sym = { id: string; name: L4; weights: number[]; active: boolean };
type Gift = { reward: string; amount: number; times_bet: boolean };   // one reward of a row (owner 12-03: B)
type Row = { id: string; match: string; symbol: string; rewards: Gift[]; active: boolean };
type Slot = { symbols: Sym[]; paytable: Row[]; spins: { initial: number; per_hour: number; max: number }; bets: { x: number; min_spins: number }[] };
type Odds = { cells: { id: string; p: number[] }[]; rows: { id: string; p: number }[]; hit: number; per_spin: Record<string, number>;
              combos: { symbol: string; match: string; p: number }[] };   // chance of each symbol x match (the 組合 menu, owner 12-03)
type Theme = { code: string; name: L4; assets: Record<string, string> };
const TABS = ['symbols', 'paytable', 'spins', 'odds'] as const;   // 指定結果 moved to 對戰 › 測試 (owner 12-03)
const inp = 'rounded border px-2 py-1';
const pct = (p: number) => `${(p * 100).toFixed(p < 0.01 ? 3 : 2)}%`;
const oneIn = (p: number) => (p > 0 ? `1 / ${Math.round(1 / p).toLocaleString()}` : '—');

export default function SlotPage() {
  const t = useTranslations('slot');
  const [d, setD] = useState<Slot | null>(null);
  const [odds, setOdds] = useState<Odds | null>(null);
  const [kinds, setKinds] = useState<string[]>([]);
  const [matches, setMatches] = useState<string[]>([]);
  const [themes, setThemes] = useState<Theme[]>([]);
  const [tab, setTab] = useState<(typeof TABS)[number]>('symbols');
  const [msg, setMsg] = useState('');
  const [pick, setPick] = useState<{ theme: string; sym: string } | null>(null);

  const load = () => api<{ data: Slot; odds: Odds; kinds: string[]; matches: string[] }>('/slot')
    .then((r) => { const { mode: _m, random_coin: _r, ...rest } = r.data as Slot & { mode?: string; random_coin?: number[] };   // owner 12-03: no random gold; a DB copy saved before still has them
      setD(rest as Slot); setOdds(r.odds); setKinds(r.kinds); setMatches(r.matches); }).catch((e) => setMsg(e.message));
  const loadThemes = () => api<{ themes: Theme[] }>('/themes').then((r) => setThemes(r.themes)).catch(() => {});
  useEffect(() => { load(); loadThemes(); }, []);
  const [oddsErr, setOddsErr] = useState('');                        // why the draft cannot be counted (server's reason)
  useEffect(() => {                                                  // owner 12-03: weights typed -> odds 0.3 s later
    if (!d) return;                                                  // not loaded yet
    const h = setTimeout(() => api<Odds>('/slot/odds', { method: 'POST', body: JSON.stringify(d) })
      .then((o) => { setOdds(o); setOddsErr(''); }).catch((e) => setOddsErr((e as Error).message)), 300);
    return () => clearTimeout(h);                                    // typing again restarts the wait
  }, [d]);
  const rowP = (id: string) => odds?.rows.find((r) => r.id === id)?.p ?? 0;                    // a paytable row's chance
  const cellP = (id: string) => odds?.cells.find((c) => c.id === id)?.p ?? [0, 0, 0];         // a symbol's chance per reel
  const ss = useSort(d?.symbols ?? [], (x, k) => {                   // 圖案表: what each column sorts by
    const p = cellP(x.id);
    return k === 'id' ? x.id : k.startsWith('n_') ? x.name[k.slice(2) as keyof L4] : k.startsWith('w') ? +x.weights[+k.slice(1)]
      : k.startsWith('p') ? p[+k.slice(1)] : k === 'three' ? p[0] * p[1] * p[2] : x.active ? 1 : 0; });
  const ps = useSort(d?.paytable ?? [], (x, k) => k === 'chance' ? rowP(x.id)   // 組合表 + 賠率表 tab
    : k === 'avg' ? x.rewards.reduce((n, g) => n + rowP(x.id) * g.amount, 0) : k === 'active' ? (x.active ? 1 : 0)
    : k === 'combo' ? `${x.symbol}|${x.match}` : String(x[k as 'id' | 'match' | 'symbol'] ?? ''));
  if (!d) return <div className="text-sm">{msg || '…'}</div>;

  const set = (p: Partial<Slot>) => setD({ ...d, ...p });
  const sym = (i: number, p: Partial<Sym>) => set({ symbols: d.symbols.map((x, j) => (j === i ? { ...x, ...p } : x)) });
  const row = (i: number, p: Partial<Row>) => set({ paytable: d.paytable.map((x, j) => (j === i ? { ...x, ...p } : x)) });
  const gifts = (i: number) => { const r = d.paytable[i];            // the rewards of row i: one line each + 「＋ 獎勵」
    const g = (k: number, p: Partial<Gift>) => row(i, { rewards: r.rewards.map((x, j) => (j === k ? { ...x, ...p } : x)) });
    return <div className="space-y-1">{r.rewards.map((x, k) => <div key={k} className="flex items-center gap-1">
      <select className={inp} value={x.reward} onChange={(e) => g(k, { reward: e.target.value })}>
        {kinds.map((v) => <option key={v} value={v}>{t(`kind.${v}`)}</option>)}</select>{/* 獎勵 */}
      <input type="number" min={0} className={`${inp} w-28 text-right`} value={x.amount} onChange={(e) => g(k, { amount: +e.target.value })} />
      <label className="text-xs"><input type="checkbox" checked={x.times_bet} onChange={(e) => g(k, { times_bet: e.target.checked })} /> {t('timesBet')}</label>
      {r.rewards.length > 1 && <button onClick={() => row(i, { rewards: r.rewards.filter((_, j) => j !== k) })} className="px-1 text-rose-600">✕</button>}</div>)}
      <button onClick={() => row(i, { rewards: [...r.rewards, { reward: 'coin', amount: 0, times_bet: true }] })}
        className="text-xs text-blue-700 underline">{t('addGift')}</button></div>; };   // ＋ 獎勵
  const save = async () => {
    try { const r = await api<{ data: Slot; odds: Odds }>('/slot', { method: 'PUT', body: JSON.stringify(d) }); setD(r.data); setOdds(r.odds); setMsg(t('saved')); }
    catch (e) { setMsg((e as Error).message); }
  };
  const doImport = async () => { try { await api('/slot/import', { method: 'POST' }); await load(); setMsg(t('imported')); } catch (e) { setMsg((e as Error).message); } };
  const pickPic = async (m: MediaItem) => {
    if (!pick) return;
    try { await api(`/themes/${pick.theme}/assets/${encodeURIComponent(`home.symbol_${pick.sym}`)}`, { method: 'PUT', body: JSON.stringify({ asset_id: m.id }) }); setPick(null); loadThemes(); }
    catch (e) { setMsg((e as Error).message); }
  };
  const symName = (id: string) => d.symbols.find((s) => s.id === id)?.name.zh_tw ?? id;

  const oddsBlock = odds && <div className="space-y-3">
    {oddsErr && <div className="rounded bg-rose-50 p-2 text-rose-700">{oddsErr}</div>}{/* draft refused: old numbers */}
    <div className="flex items-start gap-4">{/* owner 12-03: combo table, totals to its right */}
    <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr>{ps.th('id', t('id'))}{ps.th('combo', t('combo'))}
      <th className="p-2">{t('rewards')}</th>{ps.th('active', t('active'))}{ps.th('chance', t('chance'))}<th className="p-2">{t('oneIn')}</th>{ps.th('avg', t('avg'))}<th /></tr></thead>
      <tbody>{ps.order.map((i) => { const x = d.paytable[i]; const p = rowP(x.id);   // sorted view; i = the stored row
        const a = x.rewards.reduce((n, g) => n + p * g.amount, 0);   // average per spin at bet 1, all its rewards
        return <tr key={i} className="border-t">
          <td className="p-1"><input className={`${inp} w-32 font-mono`} value={x.id} onChange={(e) => row(i, { id: e.target.value })} /></td>
          <td className="p-1"><select className={inp} value={`${x.symbol}|${x.match}`}                  // 組合: symbol x how many, with its chance
            onChange={(e) => { const [symbol, match] = e.target.value.split('|'); row(i, { symbol, match }); }}>
            {(odds.combos ?? []).filter((c) => matches.includes(c.match)).map((c) => <option key={`${c.symbol}|${c.match}`} value={`${c.symbol}|${c.match}`}>
              {symName(c.symbol)} · {t(`match.${c.match}`)}　{pct(c.p)}　{oneIn(c.p)}</option>)}</select></td>
          <td className="p-1">{gifts(i)}</td>{/* 獎勵 x n (owner 12-03) */}
          <td className="p-1 text-center"><input type="checkbox" checked={x.active} onChange={(e) => row(i, { active: e.target.checked })} /></td>{/* 啟用 */}
          <td className="p-2 text-right font-mono">{pct(p)}</td><td className="p-2 text-right font-mono">{oneIn(p)}</td>
          <td className="p-2 text-right font-mono">{a.toFixed(a < 1 ? 4 : 0)}</td>
          <td><button onClick={() => set({ paytable: d.paytable.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td></tr>; })}</tbody>
      <tfoot><tr><td className="p-2" colSpan={8}><button className="rounded border px-2"
        onClick={() => set({ paytable: [...d.paytable, { id: '', match: 'three', symbol: d.symbols[0]?.id ?? '', rewards: [{ reward: 'coin', amount: 0, times_bet: true }], active: true }] })}>{t('add')}</button></td></tr></tfoot>
    </table>
    <table className="w-fit rounded border bg-white">{/* the totals, one line each */}
      <caption className="p-2 text-left font-medium">{t('perSpinTitle')}</caption>
      <tbody><tr className="border-t"><td className="p-2">{t('hitShort')}</td><td className="p-2 text-right font-mono">{pct(odds.hit)}</td></tr>
        {Object.entries(odds.per_spin).map(([k, v]) => <tr key={k} className="border-t"><td className="p-2">{t(`kind.${k}`)}</td>
          <td className="p-2 text-right font-mono">{v < 1 ? v.toFixed(4) : Math.round(v).toLocaleString()}</td></tr>)}</tbody></table>
    </div>
  </div>;
  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-center justify-between">
        <Breadcrumbs />
        <div className="flex gap-2">
          <button onClick={doImport} className="rounded border bg-white px-3 py-1">{t('import')}</button>
          <button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
        </div>
      </div>
      {msg && <div className="rounded bg-slate-100 p-2">{msg}</div>}
      <div className="flex border-b">
        {TABS.map((x) => <button key={x} onClick={() => setTab(x)} className={`-mb-px border-b-2 px-4 py-2 ${tab === x ? 'border-sky-700 font-medium text-sky-700' : 'border-transparent text-slate-500'}`}>{t(`tab.${x}`)}</button>)}
      </div>

      {tab === 'symbols' && (
        <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr>
          {ss.th('id', 'id')}{(['zh_tw', 'zh_cn', 'en', 'ja'] as const).map((l) => ss.th(`n_${l}`, l))}
          {ss.th('w0', t('w1'))}{ss.th('w1', t('w2'))}{ss.th('w2', t('w3'))}
          {[0, 1, 2].map((n) => ss.th(`p${n}`, t('perReel', { n: n + 1 })))}{ss.th('three', t('three'))}<th className="p-2">{t('oneIn')}</th>
          {ss.th('active', t('active'))}
          {themes.map((th) => <th key={th.code} className="p-2">{th.name.zh_tw}</th>)}<th /></tr></thead>
          <tbody>{ss.order.map((i) => { const s = d.symbols[i]; return (
            <tr key={i} className="border-t">
              <td className="p-1"><input className={`${inp} w-24 font-mono`} value={s.id} onChange={(e) => sym(i, { id: e.target.value })} /></td>
              {(['zh_tw', 'zh_cn', 'en', 'ja'] as const).map((l) => <td key={l} className="p-1"><input className={`${inp} w-24`} value={s.name[l]} onChange={(e) => sym(i, { name: { ...s.name, [l]: e.target.value } })} /></td>)}
              {[0, 1, 2].map((k) => <td key={k} className="p-1"><input type="number" min={0} className={`${inp} w-16`} value={s.weights[k]}
                onChange={(e) => sym(i, { weights: s.weights.map((w, j) => (j === k ? +e.target.value : w)) })} /></td>)}
              {(() => { const p = odds?.cells.find((c) => c.id === s.id)?.p ?? [0, 0, 0];   // this symbol, each reel
                return <>{p.map((x, k) => <td key={k} className="p-1 text-right font-mono">{pct(x)}</td>)}
                  <td className="p-1 text-right font-mono">{pct(p[0] * p[1] * p[2])}</td>{/* three alike */}
                  <td className="p-1 text-right font-mono">{oneIn(p[0] * p[1] * p[2])}</td></>; })()}
              <td className="p-1 text-center"><input type="checkbox" checked={s.active} onChange={(e) => sym(i, { active: e.target.checked })} /></td>
              {themes.map((th) => { const aid = th.assets[`home.symbol_${s.id}`]; return (
                <td key={th.code} className="p-1"><button onClick={() => setPick({ theme: th.code, sym: s.id })} className="h-12 w-12 rounded border border-dashed">
                  {aid ? <img src={`/api/v1/admin/assets/${aid}/thumb?size=160&crop=fit`} alt="" className="h-full w-full object-contain" /> : '＋'}</button></td>); })}
              <td><button onClick={() => set({ symbols: d.symbols.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td>
            </tr>); })}</tbody>
          <tbody className="border-t-2 font-medium"><tr>{/* 合計 (owner 12-03): weights and chances of the 3 reels */}
            <td className="p-2" colSpan={5}>{t('total')}</td>{/* under id + 4 names */}
            {[0, 1, 2].map((k) => <td key={k} className="p-2 text-right font-mono">{/* weights summed, active symbols only */}
              {d.symbols.filter((s) => s.active).reduce((n, s) => n + (+s.weights[k] || 0), 0)}</td>)}
            {[0, 1, 2].map((k) => <td key={k} className="p-2 text-right font-mono">{/* each reel's chances: 100% */}
              {pct((odds?.cells ?? []).reduce((n, c) => n + c.p[k], 0))}</td>)}
            {(() => { const s3 = (odds?.cells ?? []).reduce((n, c) => n + c.p[0] * c.p[1] * c.p[2], 0);   // any three alike
              return <><td className="p-2 text-right font-mono">{pct(s3)}</td><td className="p-2 text-right font-mono">{oneIn(s3)}</td></>; })()}
            <td colSpan={2 + themes.length} /></tr></tbody>{/* 啟用, pictures, ✕ */}
          <tfoot><tr><td className="p-2" colSpan={4}><button onClick={() => set({ symbols: [...d.symbols, { id: '', name: { en: '', ja: '', zh_tw: '', zh_cn: '' }, weights: [10, 10, 10], active: true }] })} className="rounded border px-2">{t('add')}</button>
            <span className="ml-2 text-slate-500">{t('picHint')}</span></td></tr></tfoot>
        </table>)}
      {tab === 'symbols' && oddsBlock}

      {tab === 'paytable' && (
        <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr>
          {ps.th('id', t('id'))}{ps.th('match', t('matchLabel'))}{ps.th('symbol', t('symbol'))}<th className="p-2">{t('rewards')}</th>
          {ps.th('active', t('active'))}{ps.th('chance', t('chance'))}<th /></tr></thead>
          <tbody>{ps.order.map((i) => { const r = d.paytable[i]; return (
            <tr key={i} className="border-t">
              <td className="p-1"><input className={`${inp} w-36 font-mono`} value={r.id} onChange={(e) => row(i, { id: e.target.value })} /></td>
              <td className="p-1"><select className={inp} value={r.match} onChange={(e) => row(i, { match: e.target.value })}>{matches.map((m) => <option key={m} value={m}>{t(`match.${m}`)}</option>)}</select></td>
              <td className="p-1"><select className={inp} value={r.symbol} onChange={(e) => row(i, { symbol: e.target.value })}>{d.symbols.map((s) => <option key={s.id} value={s.id}>{symName(s.id)}</option>)}</select></td>
              <td className="p-1">{gifts(i)}</td>
              <td className="p-1 text-center"><input type="checkbox" checked={r.active} onChange={(e) => row(i, { active: e.target.checked })} /></td>
              <td className="p-1 text-right font-mono">{(() => { const p = odds?.rows.find((x) => x.id === r.id)?.p ?? 0; return `${pct(p)}（${oneIn(p)}）`; })()}</td>
              <td><button onClick={() => set({ paytable: d.paytable.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td>
            </tr>); })}</tbody>
          <tfoot><tr><td className="p-2" colSpan={8}><button onClick={() => set({ paytable: [...d.paytable, { id: '', match: 'three', symbol: d.symbols[0]?.id ?? '', rewards: [{ reward: 'coin', amount: 0, times_bet: true }], active: true }] })} className="rounded border px-2">{t('add')}</button>
            <span className="ml-2 text-slate-500">{t('payHint')}</span></td></tr></tfoot>
        </table>)}

      {tab === 'spins' && (
        <div className="space-y-3">
          <div className="flex gap-4 rounded border bg-white p-3">
            {(['initial', 'per_hour', 'max'] as const).map((k) => <label key={k}>{t(`spins.${k}`)}<input type="number" className={`${inp} ml-2 w-24`} value={d.spins[k]} onChange={(e) => set({ spins: { ...d.spins, [k]: +e.target.value } })} /></label>)}
          </div>
          <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr><th className="p-2">{t('betX')}</th><th className="p-2">{t('minSpins')}</th><th /></tr></thead>
            <tbody>{d.bets.map((b, i) => (
              <tr key={i} className="border-t">
                <td className="p-1"><input type="number" min={1} className={`${inp} w-20`} value={b.x} onChange={(e) => set({ bets: d.bets.map((x, j) => (j === i ? { ...x, x: +e.target.value } : x)) })} /></td>
                <td className="p-1"><input type="number" min={0} className={`${inp} w-24`} value={b.min_spins} onChange={(e) => set({ bets: d.bets.map((x, j) => (j === i ? { ...x, min_spins: +e.target.value } : x)) })} /></td>
                <td><button onClick={() => set({ bets: d.bets.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td>
              </tr>))}</tbody>
            <tfoot><tr><td className="p-2"><button onClick={() => set({ bets: [...d.bets, { x: 1, min_spins: 0 }] })} className="rounded border px-2">{t('add')}</button></td></tr></tfoot>
          </table>
        </div>)}

      {tab === 'odds' && <div className="space-y-3"><div className="rounded border bg-white p-3">{t('oddsNote')}</div>{oddsBlock}</div>}

      {pick && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setPick(null)}>
          <div className="max-h-[90vh] w-[90vw] overflow-auto rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex justify-between"><b>{t('pickFor', { sym: symName(pick.sym), theme: themes.find((x) => x.code === pick.theme)?.name.zh_tw ?? '' })}</b>
              <button onClick={() => setPick(null)} className="rounded border px-3 py-1">{t('close')}</button></div>
            <MediaBrowser onPick={pickPic} />
          </div>
        </div>)}
    </div>
  );
}

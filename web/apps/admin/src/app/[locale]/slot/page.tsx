'use client';
// 拉霸機 (owner 11-29): symbols (names, per-reel weights, a picture per theme), paytable (combos and rewards), spins and
// bets, and the exact odds (the table to publish). The whole setup is backend/data/global/slot.json; Save writes the
// file and the DB copy; the odds are computed by the API from what is saved.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import MediaBrowser, { MediaItem } from '@/components/MediaBrowser';

type L4 = { en: string; ja: string; zh_tw: string; zh_cn: string };
type Sym = { id: string; name: L4; weights: number[]; active: boolean };
type Row = { id: string; match: string; symbol: string; reward: string; amount: number; times_bet: boolean; active: boolean };
type Slot = { mode: string; random_coin: number[]; symbols: Sym[]; paytable: Row[]; spins: { initial: number; per_hour: number; max: number }; bets: { x: number; min_spins: number }[] };
type Odds = { cells: { id: string; p: number[] }[]; rows: { id: string; p: number }[]; hit: number; per_spin: Record<string, number> };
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
    .then((r) => { setD(r.data); setOdds(r.odds); setKinds(r.kinds); setMatches(r.matches); }).catch((e) => setMsg(e.message));
  const loadThemes = () => api<{ themes: Theme[] }>('/themes').then((r) => setThemes(r.themes)).catch(() => {});
  useEffect(() => { load(); loadThemes(); }, []);
  if (!d) return <div className="text-sm">{msg || '…'}</div>;

  const set = (p: Partial<Slot>) => setD({ ...d, ...p });
  const sym = (i: number, p: Partial<Sym>) => set({ symbols: d.symbols.map((x, j) => (j === i ? { ...x, ...p } : x)) });
  const row = (i: number, p: Partial<Row>) => set({ paytable: d.paytable.map((x, j) => (j === i ? { ...x, ...p } : x)) });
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

  return (
    <div className="space-y-3 text-sm">
      <div className="flex items-center justify-between">
        <Breadcrumbs items={[{ label: t('title') }]} />
        <div className="flex gap-2">
          <button onClick={doImport} className="rounded border bg-white px-3 py-1">{t('import')}</button>
          <button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
        </div>
      </div>
      {msg && <div className="rounded bg-slate-100 p-2">{msg}</div>}
      <div className="flex items-center gap-3 rounded border bg-white p-3">                {/* mode */}
        <span>{t('mode')}</span>
        <select className={inp} value={d.mode} onChange={(e) => set({ mode: e.target.value })}>
          <option value="paytable">{t('modePaytable')}</option><option value="random">{t('modeRandom')}</option></select>
        {d.mode === 'random' && <span>{t('randomCoin')}
          <input type="number" className={`${inp} ml-2 w-28`} value={d.random_coin[0]} onChange={(e) => set({ random_coin: [+e.target.value, d.random_coin[1]] })} /> –
          <input type="number" className={`${inp} w-28`} value={d.random_coin[1]} onChange={(e) => set({ random_coin: [d.random_coin[0], +e.target.value] })} /></span>}
      </div>
      <div className="flex border-b">
        {TABS.map((x) => <button key={x} onClick={() => setTab(x)} className={`-mb-px border-b-2 px-4 py-2 ${tab === x ? 'border-sky-700 font-medium text-sky-700' : 'border-transparent text-slate-500'}`}>{t(`tab.${x}`)}</button>)}
      </div>

      {tab === 'symbols' && (
        <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr>
          <th className="p-2">id</th>{(['zh_tw', 'zh_cn', 'en', 'ja'] as const).map((l) => <th key={l} className="p-2">{l}</th>)}
          <th className="p-2">{t('w1')}</th><th className="p-2">{t('w2')}</th><th className="p-2">{t('w3')}</th><th className="p-2">{t('active')}</th>
          {themes.map((th) => <th key={th.code} className="p-2">{th.name.zh_tw}</th>)}<th /></tr></thead>
          <tbody>{d.symbols.map((s, i) => (
            <tr key={i} className="border-t">
              <td className="p-1"><input className={`${inp} w-24 font-mono`} value={s.id} onChange={(e) => sym(i, { id: e.target.value })} /></td>
              {(['zh_tw', 'zh_cn', 'en', 'ja'] as const).map((l) => <td key={l} className="p-1"><input className={`${inp} w-24`} value={s.name[l]} onChange={(e) => sym(i, { name: { ...s.name, [l]: e.target.value } })} /></td>)}
              {[0, 1, 2].map((k) => <td key={k} className="p-1"><input type="number" min={0} className={`${inp} w-16`} value={s.weights[k]}
                onChange={(e) => sym(i, { weights: s.weights.map((w, j) => (j === k ? +e.target.value : w)) })} /></td>)}
              <td className="p-1 text-center"><input type="checkbox" checked={s.active} onChange={(e) => sym(i, { active: e.target.checked })} /></td>
              {themes.map((th) => { const aid = th.assets[`home.symbol_${s.id}`]; return (
                <td key={th.code} className="p-1"><button onClick={() => setPick({ theme: th.code, sym: s.id })} className="h-12 w-12 rounded border border-dashed">
                  {aid ? <img src={`/api/v1/admin/assets/${aid}/thumb?size=160&crop=fit`} alt="" className="h-full w-full object-contain" /> : '＋'}</button></td>); })}
              <td><button onClick={() => set({ symbols: d.symbols.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td>
            </tr>))}</tbody>
          <tfoot><tr><td className="p-2" colSpan={4}><button onClick={() => set({ symbols: [...d.symbols, { id: '', name: { en: '', ja: '', zh_tw: '', zh_cn: '' }, weights: [10, 10, 10], active: true }] })} className="rounded border px-2">{t('add')}</button>
            <span className="ml-2 text-slate-500">{t('picHint')}</span></td></tr></tfoot>
        </table>)}

      {tab === 'paytable' && (
        <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr>
          {['id', 'matchLabel', 'symbol', 'reward', 'amount', 'timesBet', 'active', 'chance'].map((c) => <th key={c} className="p-2">{t(c)}</th>)}<th /></tr></thead>
          <tbody>{d.paytable.map((r, i) => (
            <tr key={i} className="border-t">
              <td className="p-1"><input className={`${inp} w-36 font-mono`} value={r.id} onChange={(e) => row(i, { id: e.target.value })} /></td>
              <td className="p-1"><select className={inp} value={r.match} onChange={(e) => row(i, { match: e.target.value })}>{matches.map((m) => <option key={m} value={m}>{t(`match.${m}`)}</option>)}</select></td>
              <td className="p-1"><select className={inp} value={r.symbol} onChange={(e) => row(i, { symbol: e.target.value })}>{d.symbols.map((s) => <option key={s.id} value={s.id}>{symName(s.id)}</option>)}</select></td>
              <td className="p-1"><select className={inp} value={r.reward} onChange={(e) => row(i, { reward: e.target.value })}>{kinds.map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}</select></td>
              <td className="p-1"><input type="number" className={`${inp} w-28`} value={r.amount} onChange={(e) => row(i, { amount: +e.target.value })} /></td>
              <td className="p-1 text-center"><input type="checkbox" checked={r.times_bet} onChange={(e) => row(i, { times_bet: e.target.checked })} /></td>
              <td className="p-1 text-center"><input type="checkbox" checked={r.active} onChange={(e) => row(i, { active: e.target.checked })} /></td>
              <td className="p-1 text-right font-mono">{(() => { const p = odds?.rows.find((x) => x.id === r.id)?.p ?? 0; return `${pct(p)}（${oneIn(p)}）`; })()}</td>
              <td><button onClick={() => set({ paytable: d.paytable.filter((_, j) => j !== i) })} className="px-2 text-rose-600">✕</button></td>
            </tr>))}</tbody>
          <tfoot><tr><td className="p-2" colSpan={8}><button onClick={() => set({ paytable: [...d.paytable, { id: '', match: 'three', symbol: d.symbols[0]?.id ?? '', reward: 'coin', amount: 0, times_bet: true, active: true }] })} className="rounded border px-2">{t('add')}</button>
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

      {tab === 'odds' && odds && (
        <div className="space-y-3">
          <div className="rounded border bg-white p-3">{t('oddsNote')}</div>
          <div className="flex gap-6 rounded border bg-white p-3">
            <div>{t('hit')}：<b>{pct(odds.hit)}</b></div>
            {Object.entries(odds.per_spin).map(([k, v]) => <div key={k}>{t(`kind.${k}`)}／{t('perSpin')}：<b>{v < 1 ? v.toFixed(4) : Math.round(v).toLocaleString()}</b></div>)}
          </div>
          <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr><th className="p-2">{t('symbol')}</th><th className="p-2">{t('w1')}</th><th className="p-2">{t('w2')}</th><th className="p-2">{t('w3')}</th></tr></thead>
            <tbody>{odds.cells.map((c) => <tr key={c.id} className="border-t"><td className="p-2">{symName(c.id)}</td>{c.p.map((p, i) => <td key={i} className="p-2 text-right font-mono">{pct(p)}</td>)}</tr>)}</tbody></table>
          <table className="w-fit bg-white"><thead className="text-left text-slate-500"><tr><th className="p-2">{t('id')}</th><th className="p-2">{t('chance')}</th></tr></thead>
            <tbody>{odds.rows.map((r) => <tr key={r.id} className="border-t"><td className="p-2 font-mono">{r.id}</td><td className="p-2 text-right font-mono">{pct(r.p)}（{oneIn(r.p)}）</td></tr>)}</tbody></table>
        </div>)}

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

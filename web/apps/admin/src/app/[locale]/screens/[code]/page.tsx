'use client';
// One game screen: basic fields, elements, texts (4 languages), asset slots (game / era), settings used. Save = file + DB.
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import Sketchboard, { Box } from '@/components/Sketchboard';       // 9:16 sketch with preset boxes (11-29)
import MediaBrowser, { MediaItem } from '@/components/MediaBrowser';   // pick a reference picture

type L4 = { en: string; ja: string; zh_tw: string; zh_cn: string };
type El = { id: string; name: L4; kind: string; source: string; note: string };
type Tx = { key: string; value: L4 };
type As = { slot: string; name: L4; scope: string; size: string; asset_id: string };
type Screen = { code: string; name: L4; tab: string; route: string; status: string; doc: string;
                elements: El[]; texts: Tx[]; assets: As[]; settings: string[]; layout: Box[]; references: string[] };
type EraRow = { code: string; name: { zh?: string | null }; counts: unknown };
type Theme = { code: string; name: L4; assets: Record<string, string> };
const LANGS = ['zh_tw', 'zh_cn', 'en', 'ja'] as const;               // every text in 4 languages
const E4: L4 = { en: '', ja: '', zh_tw: '', zh_cn: '' };             // a new empty text
const inp = 'w-full rounded border px-2 py-1';                       // input style

export default function ScreenPage() {
  const { code } = useParams<{ code: string }>();                    // e.g. home
  const t = useTranslations('screens');
  const locale = useLocale();
  const [s, setS] = useState<Screen | null>(null);                   // the screen being edited
  const [msg, setMsg] = useState('');
  const [themes, setThemes] = useState<Theme[]>([]);                  // skinnable themes
  const [theme, setTheme] = useState('');                            // the theme shown in the sketch
  const [eras, setEras] = useState<EraRow[]>([]);                    // eras with a stored era.json
  const [era, setEra] = useState('');                                // the era shown in the sketch
  const [eraAssets, setEraAssets] = useState<Record<string, string>>({});   // its era.json screens
  const [refPick, setRefPick] = useState(false);                     // picking a reference picture
  const [big, setBig] = useState('');                                // a reference shown large

  useEffect(() => { api<Screen>(`/screens/${code}`).then(setS).catch((e) => setMsg((e as Error).message)); }, [code]);
  const loadThemes = () => api<{ active: string; themes: Theme[] }>('/themes')
    .then((r) => { setThemes(r.themes); setTheme((x) => x || r.active || r.themes[0]?.code || ''); }).catch((e) => setMsg((e as Error).message));
  useEffect(() => { loadThemes(); }, []);
  useEffect(() => { api<EraRow[]>('/eras').then((r) => { const ok = r.filter((x) => x.counts); setEras(ok); setEra((x) => x || ok[0]?.code || ''); }).catch(() => {}); }, []);
  const loadEra = (c: string) => c && api<{ screens?: Record<string, string> }>(`/eras/${c}/data`).then((d) => setEraAssets(d.screens ?? {})).catch((e) => setMsg((e as Error).message));
  useEffect(() => { loadEra(era); }, [era]);
  if (!s) return <div className="text-sm">{msg || '…'}</div>;
  const labels = Object.fromEntries([...s.elements.map((e) => [e.id, e.name.zh_tw]), ...s.assets.map((a) => [a.slot, a.name.zh_tw])]);
  const pickAsset = async (a: As, assetId: string) => {               // one slot from the 素材庫
    try {
      if (a.scope === 'era') {                                       // this era's era.json screens (file + DB)
        await api(`/eras/${era}/screens/${encodeURIComponent(`${code}.${a.slot}`)}`, { method: 'PUT', body: JSON.stringify({ asset_id: assetId }) });
        loadEra(era);
      } else if (a.scope === 'theme') {                              // the theme file + DB
        await api(`/themes/${theme}/assets/${encodeURIComponent(`${code}.${a.slot}`)}`, { method: 'PUT', body: JSON.stringify({ asset_id: assetId }) });
        loadThemes();
      } else {                                                       // game: the screen's own slot, saved at once
        const next = { ...s, assets: s.assets.map((x) => (x.slot === a.slot ? { ...x, asset_id: assetId } : x)) };
        setS(await api<Screen>(`/screens/${code}`, { method: 'PUT', body: JSON.stringify(next) }));
      }
      setMsg(t('saved'));
    } catch (e) { setMsg((e as Error).message); }
  };

  const set = (patch: Partial<Screen>) => setS({ ...s, ...patch });  // change top-level fields
  const upd = <T,>(k: 'elements' | 'texts' | 'assets', i: number, v: Partial<T>) =>   // change one row of a list
    set({ [k]: (s[k] as T[]).map((x, j) => (j === i ? { ...x, ...v } : x)) } as Partial<Screen>);
  const del = (k: 'elements' | 'texts' | 'assets', i: number) => set({ [k]: (s[k] as unknown[]).filter((_, j) => j !== i) } as Partial<Screen>);
  const save = async () => {
    try { setS(await api<Screen>(`/screens/${code}`, { method: 'PUT', body: JSON.stringify(s) })); setMsg(t('saved')); }
    catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div className="space-y-4 text-sm">
      <div className="flex items-center justify-between">
        <Breadcrumbs items={[{ label: t('title'), href: '/screens' }, { label: s.name.zh_tw }]} />
        <button onClick={save} className="rounded bg-slate-800 px-4 py-1 text-white">{t('save')}</button>
      </div>
      {msg && <div className="rounded bg-slate-100 p-2">{msg}</div>}

      <section className="rounded border bg-white p-3">                {/* 草圖板 */}
        <div className="mb-2 flex items-center gap-3">
          <h2 className="font-bold">{t('sketch')}</h2>
          <label>{t('theme')}<select className="ml-2 rounded border px-2 py-1" value={theme} onChange={(e) => setTheme(e.target.value)}>
            {themes.map((x) => <option key={x.code} value={x.code}>{x.name.zh_tw}</option>)}</select></label>
          <label>{t('era')}<select className="ml-2 rounded border px-2 py-1" value={era} onChange={(e) => setEra(e.target.value)}>
            {eras.map((x) => <option key={x.code} value={x.code}>{x.name.zh ?? x.code}</option>)}</select></label>
        </div>
        <Sketchboard screen={code} layout={s.layout ?? []} slots={s.assets} labels={labels}
                     themeAssets={themes.find((x) => x.code === theme)?.assets ?? {}}
                     eraAssets={eraAssets} onLayout={(b) => set({ layout: b })} onPick={(a, id) => pickAsset(a as As, id)} />
        <div className="mt-3">                                         {/* reference pictures (mock-ups) */}
          <div className="mb-1 font-bold">{t('references')}</div>
          <div className="flex flex-wrap gap-2">
            {(s.references ?? []).map((id) => (
              <div key={id} className="relative">
                <img src={`/api/v1/admin/assets/${id}/thumb?size=320&crop=fit`} alt="" onClick={() => setBig(id)} className="h-40 cursor-zoom-in rounded border object-contain" />
                <button onClick={() => set({ references: s.references.filter((x) => x !== id) })} className="absolute right-0 top-0 bg-white/80 px-1 text-rose-600">✕</button>
              </div>))}
            <button onClick={() => setRefPick(true)} className="h-40 w-24 rounded border border-dashed">{t('add')}</button>
          </div>
          <div className="text-xs text-slate-500">{t('refHint')}</div>
        </div>
      </section>
      {big && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setBig('')}>
        <img src={`/api/v1/admin/assets/${big}/file`} alt="" className="max-h-[92vh] max-w-[92vw] object-contain" /></div>}
      {refPick && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/60" onClick={() => setRefPick(false)}>
          <div className="max-h-[90vh] w-[90vw] overflow-auto rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            <div className="mb-2 flex justify-between"><b>{t('references')}</b><button onClick={() => setRefPick(false)} className="rounded border px-3 py-1">{t('close')}</button></div>
            <MediaBrowser onPick={(m: MediaItem) => { set({ references: [...(s.references ?? []), m.id] }); setRefPick(false); }} />
          </div>
        </div>)}

      <section className="grid grid-cols-4 gap-2 rounded border bg-white p-3">  {/* basic */}
        {LANGS.map((l) => (
          <label key={l}>{t('name')}（{l}）<input className={inp} value={s.name[l]} onChange={(e) => set({ name: { ...s.name, [l]: e.target.value } })} /></label>))}
        <label>{t('tabLabel')}<select className={inp} value={s.tab} onChange={(e) => set({ tab: e.target.value })}>
          {['home', 'maids', 'battlefield', 'agency', 'more', 'other'].map((x) => <option key={x} value={x}>{t(`tab.${x}`)}</option>)}</select></label>
        <label>{t('route')}<input className={inp} value={s.route} onChange={(e) => set({ route: e.target.value })} /></label>
        <label>{t('status.label')}<select className={inp} value={s.status} onChange={(e) => set({ status: e.target.value })}>
          {['planned', 'building', 'live'].map((x) => <option key={x} value={x}>{t(`status.${x}`)}</option>)}</select></label>
        <label>{t('doc')}<input className={inp} value={s.doc} onChange={(e) => set({ doc: e.target.value })} /></label>
      </section>

      <section className="rounded border bg-white p-3">                {/* elements */}
        <h2 className="mb-2 font-bold">{t('elements')}</h2>
        <table className="w-fit"><thead className="text-left text-slate-500"><tr>
          <th>id</th><th>{t('name')}</th><th>{t('kind')}</th><th>{t('source')}</th><th>{t('note')}</th><th /></tr></thead>
          <tbody>{s.elements.map((x, i) => (
            <tr key={i}>
              <td><input className={inp} value={x.id} onChange={(e) => upd<El>('elements', i, { id: e.target.value })} /></td>
              <td><input className={inp} value={x.name.zh_tw} onChange={(e) => upd<El>('elements', i, { name: { ...x.name, zh_tw: e.target.value } })} /></td>
              <td><input className={inp} value={x.kind} onChange={(e) => upd<El>('elements', i, { kind: e.target.value })} /></td>
              <td><input className={inp} value={x.source} onChange={(e) => upd<El>('elements', i, { source: e.target.value })} /></td>
              <td><input className={inp} value={x.note} onChange={(e) => upd<El>('elements', i, { note: e.target.value })} /></td>
              <td><button onClick={() => del('elements', i)} className="px-2 text-rose-600">✕</button></td>
            </tr>))}</tbody></table>
        <button onClick={() => set({ elements: [...s.elements, { id: '', name: { ...E4 }, kind: '', source: '', note: '' }] })} className="mt-2 rounded border px-2">{t('add')}</button>
      </section>

      <section className="rounded border bg-white p-3">                {/* texts */}
        <h2 className="mb-2 font-bold">{t('texts')}</h2>
        <table className="w-fit"><thead className="text-left text-slate-500"><tr><th>key</th>{LANGS.map((l) => <th key={l}>{l}</th>)}<th /></tr></thead>
          <tbody>{s.texts.map((x, i) => (
            <tr key={i}>
              <td><input className={inp} value={x.key} onChange={(e) => upd<Tx>('texts', i, { key: e.target.value })} /></td>
              {LANGS.map((l) => <td key={l}><input className={inp} value={x.value[l]} onChange={(e) => upd<Tx>('texts', i, { value: { ...x.value, [l]: e.target.value } })} /></td>)}
              <td><button onClick={() => del('texts', i)} className="px-2 text-rose-600">✕</button></td>
            </tr>))}</tbody></table>
        <button onClick={() => set({ texts: [...s.texts, { key: '', value: { ...E4 } }] })} className="mt-2 rounded border px-2">{t('add')}</button>
      </section>

      <section className="rounded border bg-white p-3">                {/* asset slots */}
        <h2 className="mb-2 font-bold">{t('assets')}</h2>
        <table className="w-fit"><thead className="text-left text-slate-500"><tr>
          <th>slot</th><th>{t('name')}</th><th>{t('scope')}</th><th>{t('size')}</th><th>asset_id</th><th /></tr></thead>
          <tbody>{s.assets.map((x, i) => (
            <tr key={i}>
              <td><input className={inp} value={x.slot} onChange={(e) => upd<As>('assets', i, { slot: e.target.value })} /></td>
              <td><input className={inp} value={x.name.zh_tw} onChange={(e) => upd<As>('assets', i, { name: { ...x.name, zh_tw: e.target.value } })} /></td>
              <td><select className={inp} value={x.scope} onChange={(e) => upd<As>('assets', i, { scope: e.target.value })}>
                <option value="game">{t('scopeGame')}</option><option value="theme">{t('scopeTheme')}</option><option value="era">{t('scopeEra')}</option></select></td>
              <td><input className={inp} value={x.size} onChange={(e) => upd<As>('assets', i, { size: e.target.value })} /></td>
              <td>{x.scope === 'game'
                ? <input className={inp} value={x.asset_id} onChange={(e) => upd<As>('assets', i, { asset_id: e.target.value })} />
                : <span className="text-slate-500">{t(x.scope === 'theme' ? 'perTheme' : 'perEra')}</span>}</td>
              <td><button onClick={() => del('assets', i)} className="px-2 text-rose-600">✕</button></td>
            </tr>))}</tbody></table>
        <button onClick={() => set({ assets: [...s.assets, { slot: '', name: { ...E4 }, scope: 'game', size: '', asset_id: '' }] })} className="mt-2 rounded border px-2">{t('add')}</button>
      </section>

      <section className="rounded border bg-white p-3">                {/* settings used */}
        <h2 className="mb-2 font-bold">{t('settings')}</h2>
        <input className={inp} value={s.settings.join(', ')} onChange={(e) => set({ settings: e.target.value.split(',').map((x) => x.trim()).filter(Boolean) })} />
      </section>
    </div>
  );
}

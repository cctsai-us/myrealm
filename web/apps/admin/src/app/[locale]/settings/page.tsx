'use client';                                                        // runs in the browser (state, clicks)
// 系統設定: every row of game.setting; edit the JSON value and save (PUT /admin/settings/{key}).
import { useCallback, useEffect, useState } from 'react';            // state + load on open
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 系統設定

type Row = { key: string; value: unknown; note: string | null; updated_at: number };   // shape of controller/setting.view()
type Wf = { name: Record<string, string>; step: string; gpu_kind: string | null; gpu_id: string | null; source: string;   // one wf.<code> setting
            graph: unknown; params?: string; config?: Record<string, unknown>; status: string; proven: { date: string; note: string }; body3d: boolean };
const WF = 'wf.';                                                    // workflow settings: wf.<code>
const ACTIVE = 'wf_active';                                          // step -> the workflow in use

function nodes(g: unknown): string[] {                               // node types of a ComfyUI graph, for the card
  const out = new Set<string>();
  const walk = (x: unknown) => {                                     // any depth (graph / workflow wrappers)
    if (Array.isArray(x)) x.forEach(walk);
    else if (x && typeof x === 'object') {
      const o = x as Record<string, unknown>;
      if (typeof o.class_type === 'string') out.add(o.class_type);   // one node
      Object.values(o).forEach(walk);
    }
  };
  walk(g);
  return [...out].sort();
}

export default function SettingsPage() {
  const t = useTranslations('settings');                             // page labels
  const m = useTranslations('menu');                                 // page title = the menu label
  const [rows, setRows] = useState<Row[]>([]);                       // every setting, as the DB holds it
  const [txt, setTxt] = useState<Record<string, string>>({});        // JSON text in each box, by key
  const [msg, setMsg] = useState('');                                // last result: saved / error
  const [open, setOpen] = useState<Record<string, boolean>>({});     // which cards show their text box (all hidden at first)
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (name keys)

  const load = useCallback(() => {                                   // read every setting from the API
    api<Row[]>('/settings').then((r) => {
      setRows(r);                                                    // the list (sorted by key in SettingRepo.all)
      setTxt(Object.fromEntries(r.map((x) => [x.key, JSON.stringify(x.value, null, 1)])));   // one box per key
    }).catch((e) => setMsg((e as Error).message));                   // the API's own error message
  }, []);
  useEffect(() => { load(); }, [load]);                              // load once when the page opens

  const save = async (r: Row) => {                                   // write one setting back
    let value: unknown;                                              // parsed JSON from the box
    try { value = JSON.parse(txt[r.key]); }                          // must be valid JSON
    catch { setMsg(t('badJson', { key: r.key })); return; }          // never send broken JSON
    try {
      await api(`/settings/${encodeURIComponent(r.key)}`, {         // PUT /admin/settings/{key}
        method: 'PUT',
        body: JSON.stringify({ value, note: r.note }),               // keep the existing note (put() overwrites it)
      });
      setMsg(t('saved', { key: r.key }));                            // tell the operator
      load();                                                        // show what the DB now holds
    } catch (e) { setMsg((e as Error).message); }                    // the API's own error message
  };

  const wfs = rows.filter((r) => r.key.startsWith(WF)).map((r) => ({ code: r.key.slice(WF.length), ...(r.value as Wf) }));   // every workflow
  const active = (rows.find((r) => r.key === ACTIVE)?.value ?? {}) as Record<string, string>;   // step -> code
  const choose = async (step: string, code: string) => {             // pick the workflow of one step
    try {
      await api(`/workflows/active/${encodeURIComponent(step)}`, { method: 'PUT', body: JSON.stringify({ code }) });   // file + DB
      setMsg(t('saved', { key: ACTIVE })); load();                   // read back
    } catch (e) { setMsg((e as Error).message); }
  };

  const [cfgTxt, setCfgTxt] = useState<Record<string, string>>({});  // config box per workflow code (owner 11-29: hi-res settings)
  const saveConfig = async (code: string, cur: unknown) => {         // 儲存 config: repo file + DB
    let config: unknown;                                             // parsed JSON from the box
    try { config = JSON.parse(cfgTxt[code] ?? JSON.stringify(cur ?? {})); }   // must be valid JSON
    catch { setMsg(t('badJson', { key: WF + code })); return; }      // never send broken JSON
    try {
      await api(`/workflows/${encodeURIComponent(code)}/config`, { method: 'PUT', body: JSON.stringify(config) });   // PUT /admin/workflows/{code}/config
      setMsg(t('saved', { key: WF + code })); load();                // read back
    } catch (e) { setMsg((e as Error).message); }
  };

  const importWf = async () => {                                     // 匯入: repo workflows/*.json -> settings
    try {
      const r = await api<{ imported: string[] }>('/workflows/import', { method: 'POST' });
      setMsg(t('wfImported', { n: r.imported.length })); load();     // 已匯入 n 個
    } catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div className="space-y-4">
      <Breadcrumbs items={[{ label: m('settings') }]} />            {/* 後台 › 系統設定 */}
      {msg && <p className="text-sm text-slate-600">{msg}</p>}       {/* last save result */}
      <section className="space-y-3 rounded border bg-white p-3">      {/* 出圖 workflow (owner 11-29) */}
        <div className="flex items-center justify-between">
          <h2 className="font-bold">{t('wfTitle')}</h2>
          <button onClick={importWf} className="rounded bg-slate-800 px-3 py-1 text-sm text-white">{t('wfImport')}</button>   {/* 匯入 */}
        </div>
        <table className="text-sm">
          <thead className="text-left text-slate-500"><tr>
            <th className="p-1 pr-4">{t('wfStep')}</th><th className="p-1 pr-4">{t('wfActive')}</th><th className="p-1">{t('wfCount')}</th></tr></thead>
          <tbody>
            {Object.keys(active).map((step) => {                       // one row per step
              const opts = wfs.filter((w) => w.step === step);         // workflows of this step
              return (
                <tr key={step} className="border-t">
                  <td className="p-1 pr-4 font-mono">{step}</td>
                  <td className="p-1 pr-4">
                    <select value={active[step]} onChange={(e) => choose(step, e.target.value)} className="rounded border px-2 py-1">
                      {opts.map((w) => <option key={w.code} value={w.code}>{w.name[lang] || w.code}</option>)}
                    </select></td>
                  <td className="p-1">{opts.length}</td>
                </tr>); })}
          </tbody>
        </table>
        <div className="grid grid-cols-2 gap-3">
          {wfs.map((w) => (                                            // one card per workflow
            <div key={w.code} className="space-y-1 rounded border p-2 text-xs">
              <div className="flex items-center justify-between">
                <span className="text-sm font-medium">{w.name[lang] || w.code}</span>
                <span className={`rounded px-2 py-0.5 ${w.status === 'approved' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>
                  {t(`wfStatus.${w.status}`)}</span>                   {/* 已核准 / 測試中 / 未確認 */}
              </div>
              <div className="font-mono text-slate-500">wf.{w.code} · {w.step}</div>
              <div>{t('wfGpu')}：{w.gpu_kind ?? '—'}{w.gpu_id ? ` · ${w.gpu_id}` : ''}</div>
              <div>{t('wfBody3d')}：{w.body3d ? t('yes') : t('no')}</div>
              <div>{t('wfProven')}：{w.proven?.date} {w.proven?.note}</div>
              <div className="break-all">{t('wfSource')}：{w.source}</div>
              {w.params && <div className="break-all">{t('wfParams')}：{w.params}</div>}
              {w.config !== undefined && (<div className="space-y-1">   {/* 可調參數 (config), editable */}
                <div>{t('wfConfig')}</div>
                <textarea className="h-20 w-full rounded border p-1 font-mono" value={cfgTxt[w.code] ?? JSON.stringify(w.config, null, 1)}
                          onChange={(e) => setCfgTxt({ ...cfgTxt, [w.code]: e.target.value })} />
                <button className="rounded bg-sky-700 px-2 py-0.5 text-white" onClick={() => saveConfig(w.code, w.config)}>{t('wfSave')}</button>
              </div>)}
              {w.graph ? (<>
                <div className="break-all">{t('wfNodes')}：{nodes(w.graph).join('、')}</div>
                <button className="rounded border px-2" onClick={() => setOpen({ ...open, [WF + w.code]: !open[WF + w.code] })}>
                  {open[WF + w.code] ? t('wfHide') : t('wfShow')}</button>
                {open[WF + w.code] && <pre className="max-h-80 overflow-auto rounded bg-slate-50 p-2">{JSON.stringify(w.graph, null, 1)}</pre>}
              </>) : null}
            </div>))}
        </div>
      </section>
      {rows.filter((r) => !r.key.startsWith(WF) && r.key !== ACTIVE && !r.key.startsWith('screen.') && !r.key.startsWith('theme.') && r.key !== 'theme_active' && r.key !== 'slot').map((r) => (
        <div key={r.key} className="w-1/2 space-y-2 rounded border bg-white p-3">  {/* one card per setting, 50% of the page width */}
          <div className="flex items-center justify-between">                      {/* top row: toggle + key left, button right */}
            <div className="flex items-center gap-2">
              <button className="w-6 rounded border font-mono text-sm"
                      aria-expanded={!!open[r.key]}                                // tells tests / screen readers the state
                      onClick={() => setOpen({ ...open, [r.key]: !open[r.key] })}>
                {open[r.key] ? '−' : '+'}                                          {/* + = show, − = hide */}
              </button>
              <div className="font-mono text-sm">{r.key}</div>                     {/* the key, as stored */}
            </div>
            <button className="rounded bg-slate-800 px-3 py-1 text-sm text-white"
                    onClick={() => save(r)}>{t('save')}</button>                  {/* save this one setting, top right */}
          </div>
          {r.note && <div className="text-xs text-slate-500">{r.note}</div>}      {/* note from the DB */}
          {open[r.key] && (                                                        // text box only when opened
            <textarea className="w-full rounded border p-2 font-mono text-xs"
                      rows={Math.min(20, (txt[r.key] ?? '').split('\n').length + 1)}   // fit the content, max 20 lines
                      value={txt[r.key] ?? ''}
                      onChange={(e) => setTxt({ ...txt, [r.key]: e.target.value })} />  // edit only this key
          )}
        </div>
      ))}
    </div>
  );
}

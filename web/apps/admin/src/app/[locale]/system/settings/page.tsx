'use client';                                                        // runs in the browser (state, clicks)
// 系統設定: every row of game.setting; edit the JSON value and save (PUT /admin/settings/{key}).
import { Fragment, useCallback, useEffect, useState } from 'react';  // state + load on open; Fragment = group rows
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files, the page language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 系統設定

type Row = { key: string; value: unknown; note: string | null; updated_at: number };   // shape of controller/setting.view()
type Wf = { name: Record<string, string>; step: string; gpu_kind: string | null; gpu_id: string | null; source: string;   // one wf.<code> setting
            graph: unknown; params?: string; config?: Record<string, unknown>; status: string; proven: { date: string; note: string }; body3d: boolean };
type Group = { code: string; name: Record<string, string>; keys: string[] };   // one settings_groups entry (DB, editable; owner 12-03)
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
  const useLocaleTag = useLocale();                                   // zh-TW: for the time of an import
  const lang = useLocaleTag.replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (name keys)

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

  const [wfRes, setWfRes] = useState('');                            // owner 12-03: the import result, shown beside its button
  const importWf = async () => {                                     // 匯入: repo workflows/*.json -> settings
    const at = new Date().toLocaleTimeString(useLocaleTag, { hour: '2-digit', minute: '2-digit' });   // when it was pressed
    setWfRes(t('importing'));                                        // shows it is running
    try {
      const r = await api<{ imported: string[] }>('/workflows/import', { method: 'POST' });
      setWfRes(`${at} ${t('wfImported', { n: r.imported.length })}：${r.imported.join('、')}`); load();   // e.g. 上午10:05 已匯入 14 個 workflow：…
    } catch (e) { setWfRes(`${at} ${(e as Error).message}`); }      // the API's message
  };

  const [edit, setEdit] = useState<Row | null>(null);                // the setting shown in the pop-up
  const own = rows.filter((r) => !r.key.startsWith(WF) && r.key !== ACTIVE && !r.key.startsWith('screen.') && !r.key.startsWith('theme.') && r.key !== 'theme_active' && r.key !== 'slot');   // same keys as the old cards
  const groups = (rows.find((r) => r.key === 'settings_groups')?.value ?? []) as Group[];   // owner 12-03: groups from the DB
  const listed = new Set(groups.flatMap((g) => g.keys));             // keys already in a group
  const all = [...groups, { code: 'other', name: { [lang]: t('groupOther') }, keys: own.map((r) => r.key).filter((k) => !listed.has(k)) }];   // new keys never vanish
  let n = 0;                                                         // # counter across the table
  const [wfEdit, setWfEdit] = useState<string | null>(null);         // the workflow shown in the pop-up (code)
  const wfGroups = (rows.find((r) => r.key === 'wf_groups')?.value ?? []) as Group[];   // owner 12-03: step groups from the DB
  const steps = [...new Set([...Object.keys(active), ...wfs.map((w) => w.step)])];   // every step (in wf_active or of a workflow)
  const wfListed = new Set(wfGroups.flatMap((g) => g.keys));         // steps already in a group
  const wfAll = [...wfGroups, { code: 'other', name: { [lang]: t('groupOther') }, keys: steps.filter((x) => !wfListed.has(x)) }];   // new steps never vanish
  let m2 = 0;                                                        // # counter of the workflow table

  return (
    <div className="space-y-4">
      <Breadcrumbs />   {/* 後台 › 系統 › 遊戲設定 (owner 12-01) */}
      {msg && <p className="text-sm text-slate-600">{msg}</p>}       {/* last save result */}
      <table className="w-full rounded border bg-white text-sm">{/* owner 12-03: groups -> keys, top of the page */}
        <thead><tr className="text-left"><th className="w-12 p-1">#</th><th className="p-1">{t('key')}</th><th className="p-1">{t('note')}</th></tr></thead>
        <tbody>{all.map((g) => (<Fragment key={g.code}>
          <tr className="bg-slate-100 font-bold"><td className="p-1" colSpan={3}>{g.name[lang] ?? g.code}（{g.keys.length}）</td></tr>{/* main row: group */}
          {g.keys.map((k) => { const r = rows.find((x) => x.key === k); n += 1; return (                                              // sub row: one key
            <tr key={k} className="border-t"><td className="p-1 text-slate-500">{n}</td>
              <td className="p-1"><button className="font-mono text-blue-700 underline" onClick={() => r && setEdit(r)}>{k}</button></td>{/* opens the pop-up */}
              <td className="p-1 text-xs text-slate-500">{r ? r.note : t('missing')}</td></tr>); })}{/* note, or "not in the DB" */}
        </Fragment>))}</tbody>
      </table>
      {edit && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={() => setEdit(null)}>   {/* backdrop closes */}
        <div className="w-2/3 space-y-2 rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
          <div className="flex items-center justify-between"><span className="font-mono">{edit.key}</span>
            <span className="space-x-2"><button className="rounded bg-slate-800 px-3 py-1 text-sm text-white" onClick={() => save(edit)}>{t('save')}</button>   {/* same save() as before */}
              <button className="rounded border px-3 py-1 text-sm" onClick={() => setEdit(null)}>{t('close')}</button></span></div>
          {edit.note && <div className="text-xs text-slate-500">{edit.note}</div>}
          <textarea className="w-full rounded border p-2 font-mono text-xs" rows={20} value={txt[edit.key] ?? ''}
                    onChange={(e) => setTxt({ ...txt, [edit.key]: e.target.value })} /></div></div>}
      <section className="space-y-3 rounded border bg-white p-3">      {/* 出圖 workflow (owner 11-29) */}
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">                    {/* owner 12-01: + / − like every other block */}
            <button className="w-6 rounded border font-mono text-sm" aria-expanded={!!open.__wf} onClick={() => setOpen({ ...open, __wf: !open.__wf })}>
              {open.__wf ? '−' : '+'}</button>
            <h2 className="font-bold">{t('wfTitle')}</h2>
          </div>
          <button onClick={importWf} className="rounded bg-slate-800 px-3 py-1 text-sm text-white">{t('wfImport')}</button>   {/* 匯入 */}
          <span className="ml-2 text-sm text-slate-600">{wfRes}</span>   {/* owner 12-03: this import's result */}
        </div>
        {open.__wf && <>
        <table className="w-full text-sm">{/* owner 12-03: workflow steps grouped like the settings table */}
          <thead><tr className="text-left text-slate-500"><th className="w-12 p-1">#</th><th className="p-1">{t('wfStep')}</th><th className="p-1">{t('wfActive')}</th>
            <th className="p-1">{t('wfState')}</th><th className="p-1">{t('wfGpu')}</th><th className="p-1">{t('wfCount')}</th></tr></thead>
          <tbody>{wfAll.map((g) => (<Fragment key={g.code}>
            <tr className="bg-slate-100 font-bold"><td className="p-1" colSpan={6}>{g.name[lang] ?? g.code}（{g.keys.length}）</td></tr>{/* main row: group */}
            {g.keys.map((step) => {                                    // sub row: one step
              const opts = wfs.filter((w) => w.step === step);         // workflows of this step
              const cur = wfs.find((w) => w.code === active[step]) ?? (opts.length === 1 ? opts[0] : undefined);   // in use (or the only one)
              m2 += 1; return (
              <tr key={step} className="border-t"><td className="p-1 text-slate-500">{m2}</td>
                <td className="p-1 font-mono">{step}</td>
                <td className="p-1">{cur && <button className="text-blue-700 underline" onClick={() => setWfEdit(cur.code)}>{cur.name[lang] || cur.code}</button>}{/* opens the pop-up */}
                  {step in active && opts.length > 1 && <select value={active[step]} onChange={(e) => choose(step, e.target.value)} className="ml-2 rounded border px-2 py-1">
                    {opts.map((w) => <option key={w.code} value={w.code}>{w.name[lang] || w.code}</option>)}</select>}</td>{/* switch only when there is a choice */}
                <td className="p-1">{cur && <span className={`rounded px-2 py-0.5 text-xs ${cur.status === 'approved' ? 'bg-emerald-100 text-emerald-800' : 'bg-amber-100 text-amber-800'}`}>{t(`wfStatus.${cur.status}`)}</span>}</td>
                <td className="p-1 text-xs">{cur ? `${cur.gpu_kind ?? '—'}${cur.gpu_id ? ` · ${cur.gpu_id}` : ''}` : '—'}</td>
                <td className="p-1">{opts.length}</td></tr>); })}
          </Fragment>))}</tbody>
        </table>
        </>}
      </section>
      {wfEdit && (() => { const w = wfs.find((x) => x.code === wfEdit); return w ? (   // owner 12-03: workflow details in a pop-up (was one card each)
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={() => setWfEdit(null)}>{/* backdrop closes */}
          <div className="max-h-[90vh] w-2/3 space-y-1 overflow-auto rounded bg-white p-4 text-xs" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center justify-between"><span className="text-sm font-medium">{w.name[lang] || w.code}</span>
              <button className="rounded border px-3 py-1 text-sm" onClick={() => setWfEdit(null)}>{t('close')}</button></div>
            <div className="font-mono text-slate-500">wf.{w.code} · {w.step}</div>
            <div>{t('wfGpu')}：{w.gpu_kind ?? '—'}{w.gpu_id ? ` · ${w.gpu_id}` : ''}</div>
            <div>{t('wfBody3d')}：{w.body3d ? t('yes') : t('no')}</div>
            <div>{t('wfProven')}：{w.proven?.date} {w.proven?.note}</div>
            <div className="break-all">{t('wfSource')}：{w.source}</div>
            {w.params && <div className="break-all">{t('wfParams')}：{w.params}</div>}
            {w.config !== undefined && (<div className="space-y-1">   {/* 可調參數 (config), editable */}
              <div>{t('wfConfig')}</div>
              <textarea className="h-32 w-full rounded border p-1 font-mono" value={cfgTxt[w.code] ?? JSON.stringify(w.config, null, 1)}
                        onChange={(e) => setCfgTxt({ ...cfgTxt, [w.code]: e.target.value })} />
              <button className="rounded bg-sky-700 px-2 py-0.5 text-white" onClick={() => saveConfig(w.code, w.config)}>{t('wfSave')}</button>
            </div>)}
            {w.graph ? (<>
              <div className="break-all">{t('wfNodes')}：{nodes(w.graph).join('、')}</div>
              <button className="rounded border px-2" onClick={() => setOpen({ ...open, [WF + w.code]: !open[WF + w.code] })}>
                {open[WF + w.code] ? t('wfHide') : t('wfShow')}</button>
              {open[WF + w.code] && <pre className="max-h-80 overflow-auto rounded bg-slate-50 p-2">{JSON.stringify(w.graph, null, 1)}</pre>}
            </>) : null}
          </div></div>) : null; })()}
    </div>
  );
}

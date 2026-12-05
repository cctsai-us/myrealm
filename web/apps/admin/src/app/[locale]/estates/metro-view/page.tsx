'use client';                                                        // state + clicks in the browser
// 我的莊園 › Metros (owner 12-04): pick a metro 選用 in 都市管理, edit its 3D params; the inputs come from
// templates/estates/metro_view.json (SchemaForm); saves through PUT /admin/metros/{id}/view.
import { useEffect, useState } from 'react';                         // state, load on pick
import { useLocale, useTranslations } from 'next-intl';              // labels; name language
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 我的莊園 › Metros
import SchemaForm from '@/components/SchemaForm';                    // inputs from the template (3b)

type Metro = { id: string; name: Record<string, string>; picked: boolean; country: string };
const SKIP = ['id', 'metro', 'region', 'updated_at'];                // set by the server, never typed (region = 都市管理's country)
const RO = ['area.heights', 'area.terrain'];                         // written by script/district_terrain.py through the API

export default function MetroViewPage() {
  const t = useTranslations('metro_view');                           // page labels
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw
  const region = (cc: string) => { try { return `${new Intl.DisplayNames([lang.replace('_', '-')], { type: 'region' }).of(cc)} (${cc})`; } catch { return cc; } };   // same names as 都市管理
  const [metros, setMetros] = useState<Metro[]>([]), [id, setId] = useState('');   // 選用 metros; the picked one
  const [spec, setSpec] = useState<Record<string, unknown> | null>(null);   // the template's row
  const [v, setV] = useState<Record<string, unknown> | null>(null), [msg, setMsg] = useState('');   // its params; result
  useEffect(() => {
    api<{ metros: Metro[] }>('/metros').then((d) => setMetros(d.metros.filter((m) => m.picked))).catch((e) => setMsg(e.message));
    api<{ schema: Record<string, unknown>[] }>('/schemas/estates/metro_view.json').then((s) => setSpec(s.schema[0])).catch((e) => setMsg(e.message));
  }, []);
  useEffect(() => { if (id) api<{ view: Record<string, unknown> | null }>(`/metros/${id}/view`).then((r) => setV(r.view ?? {})).catch((e) => setMsg(e.message)); }, [id]);
  useEffect(() => { if (id && v) localStorage.setItem(`metro_view_preview:${id}`, JSON.stringify(v)); }, [id, v]);   // the preview window reads it live
  const save = () => api<{ view: Record<string, unknown> }>(`/metros/${id}/view`, { method: 'PUT', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(v) })
    .then((r) => { setV(r.view); setMsg(t('saved')); }).catch((e) => setMsg(e.message));   // 400: the field's path
  return <div className="space-y-4"><Breadcrumbs />
    <select className="rounded border px-2 py-1" value={id} onChange={(e) => setId(e.target.value)}>
      <option value="">{t('pick')}</option>
      {metros.map((m) => <option key={m.id} value={m.id}>{`${m.name[lang] || m.name.en} (${m.id})`}</option>)}</select>
    {id && <span className="ml-3 text-sm text-slate-600">{`region：${region(metros.find((m) => m.id === id)?.country ?? '')}`}</span>}{/* as on 都市管理 */}
    {msg && <div className="text-sm text-slate-600">{msg}</div>}
    {spec && v && <><SchemaForm spec={spec} value={v} skip={SKIP} readonly={RO} onChange={setV} />
      <button className="rounded bg-blue-600 px-4 py-1 text-white" onClick={save}>{t('save')}</button>
      <button className="ml-2 rounded border px-4 py-1" onClick={() => window.open(`${location.pathname.replace(/\/$/, '')}/preview?metro=${id}`, `metro_preview_${id}`)}>{t('preview')}</button></>}{/* new window, unsaved values */}
  </div>;
}

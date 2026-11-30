'use client';                                                        // admin page runs in the browser
// 服裝 (owner 11-29, 3rd tab of the assets page): 1) uniforms 2) battle suits, rows of game.outfit by kind.
// List, add, edit: PUT /admin/outfits/{code} (kind, names in 4 languages, outfit words, reference photo, active, sort).
import { useCallback, useEffect, useState } from 'react';            // state, load once
import { useLocale, useTranslations } from 'next-intl';             // ui text, the page language
import { api } from '@/lib/api';                                     // same-origin admin API

type Outfit = { code: string; name: string; description: string | null; reference_path: string | null;   // one outfit (outfit_view)
                active: boolean; sort: number; kind: string; names: Record<string, string> };
const KINDS = ['uniform', 'battle_suit'] as const;                   // the two sections, in order
const LANGS = ['zh_tw', 'zh_cn', 'en', 'ja'] as const;               // name in 4 languages (owner rule)
const EMPTY = { code: '', names: {} as Record<string, string>, description: '', reference_path: '', active: true, sort: 0 };   // new form

export default function OutfitsTab() {                               // the tab body
  const t = useTranslations('assets.outfits');                       // texts of this tab
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw
  const [rows, setRows] = useState<Outfit[]>([]);                    // every outfit
  const [form, setForm] = useState<Record<string, typeof EMPTY>>({ uniform: { ...EMPTY }, battle_suit: { ...EMPTY } });   // one form per section
  const [editing, setEditing] = useState<Record<string, boolean>>({});   // section -> editing an existing code
  const [photo, setPhoto] = useState<Record<string, File | null>>({});   // section -> picked photo
  const [msg, setMsg] = useState('');                                // last result line

  const load = useCallback(() => {                                   // read the list
    api<Outfit[]>('/outfits').then(setRows).catch((e) => setMsg((e as Error).message));
  }, []);
  useEffect(() => { load(); }, [load]);

  const upload = async (f: File) => {                                // photo -> server path (POST /admin/uploads)
    const b64 = await new Promise<string>((ok, bad) => {             // file -> base64
      const r = new FileReader(); r.onload = () => ok(String(r.result).split(',')[1]); r.onerror = bad; r.readAsDataURL(f);
    });
    return (await api<{ ref_path: string }>('/uploads', { method: 'POST', body: JSON.stringify({ filename: f.name, data_b64: b64 }) })).ref_path;
  };

  const save = async (kind: string) => {                             // create or edit one outfit of this section
    const f = form[kind];
    if (!/^[a-z0-9_]{2,40}$/.test(f.code)) { setMsg(t('badCode')); return; }   // codes: lower letters, digits, _
    setMsg('');
    try {
      const ref = photo[kind] ? await upload(photo[kind] as File) : (f.reference_path || null);   // new photo, or keep the old one
      await api(`/outfits/${encodeURIComponent(f.code)}`, { method: 'PUT', body: JSON.stringify({
        kind, names: f.names, name: f.names.zh_tw || f.code, description: f.description || null,   // name is required by the table
        reference_path: ref, active: f.active, sort: Number(f.sort) || 0 }) });
      setMsg(t('saved', { code: f.code }));
      setForm({ ...form, [kind]: { ...EMPTY } }); setEditing({ ...editing, [kind]: false }); setPhoto({ ...photo, [kind]: null });
      load();                                                        // read back
    } catch (e) { setMsg((e as Error).message); }
  };

  const remove = async (o: Outfit) => {                              // 刪除 (owner 11-29): asks first; refused while a maid owns it
    if (!window.confirm(t('confirmDelete', { code: o.code }))) return;
    try {
      await api(`/outfits/${encodeURIComponent(o.code)}`, { method: 'DELETE' });
      setMsg(t('deleted', { code: o.code })); load();                // read back
    } catch (e) { setMsg((e as Error).message); }
  };

  const edit = (o: Outfit) => {                                      // put a row into its section's form
    setForm({ ...form, [o.kind]: { code: o.code, names: { ...o.names }, description: o.description || '', reference_path: o.reference_path || '',
                                   active: o.active, sort: o.sort } });
    setEditing({ ...editing, [o.kind]: true });
  };

  return (
    <div className="space-y-6">
      {msg && <p className="text-sm text-slate-600">{msg}</p>}       {/* last result */}
      {KINDS.map((kind, i) => {
        const f = form[kind];
        const set = (k: string, v: unknown) => setForm({ ...form, [kind]: { ...f, [k]: v } });
        return (
          <section key={kind} className="space-y-2 rounded border bg-white p-3 text-sm">
            <h2 className="font-bold">{i + 1}) {t(`kind.${kind}`)}</h2>   {/* 1) 制服 / 2) 戰鬥服 */}
            <table className="w-auto">
              <thead className="text-left text-slate-500">
                <tr>{['code', 'name', 'words', 'photo', 'active', 'sort', ''].map((c) => <th key={c} className="border-b p-2">{c && t(`col.${c}`)}</th>)}</tr>
              </thead>
              <tbody>
                {rows.filter((o) => o.kind === kind).sort((a, b) => a.sort - b.sort || a.code.localeCompare(b.code)).map((o) => (
                  <tr key={o.code} className="border-b">
                    <td className="p-2 font-mono">{o.code}</td>
                    <td className="p-2">{o.names?.[lang] || o.name}</td>
                    <td className="max-w-md p-2 text-slate-600">{o.description || '—'}</td>
                    <td className="p-2">{o.reference_path
                      ? <a href={`/api/v1/admin/outfits/${encodeURIComponent(o.code)}/photo`} target="_blank" rel="noreferrer">
                          <img src={`/api/v1/admin/outfits/${encodeURIComponent(o.code)}/photo?v=${encodeURIComponent(o.reference_path)}`} alt=""
                               loading="lazy" className="h-24 w-16 rounded border object-cover object-top" /></a>
                      : '—'}</td>
                    <td className="p-2">{o.active ? t('yes') : t('no')}</td>
                    <td className="p-2">{o.sort}</td>
                    <td className="p-2 whitespace-nowrap">
                      <button className="mr-1 rounded border px-2" onClick={() => edit(o)}>{t('edit')}</button>
                      <button className="rounded border border-rose-300 px-2 text-rose-700" onClick={() => remove(o)}>{t('delete')}</button></td>
                  </tr>))}
              </tbody>
            </table>
            <div className="grid max-w-3xl grid-cols-2 gap-2 rounded bg-slate-50 p-2">   {/* add / edit form */}
              <label className="col-span-2">{t('col.code')}
                <input value={f.code} disabled={!!editing[kind]} onChange={(e) => set('code', e.target.value.trim())}
                       className="ml-2 w-60 rounded border px-2 py-1 font-mono" /></label>
              {LANGS.map((l) => (
                <label key={l}>{t(`lang.${l}`)}
                  <input value={f.names[l] || ''} onChange={(e) => set('names', { ...f.names, [l]: e.target.value })}
                         className="ml-2 w-56 rounded border px-2 py-1" /></label>))}
              <label className="col-span-2">{t('col.words')}
                <textarea value={f.description} onChange={(e) => set('description', e.target.value)}
                          className="mt-1 h-16 w-full rounded border p-1" /></label>
              <label>{t('col.photo')}
                <input type="file" accept="image/png,image/jpeg,image/webp" className="ml-2"
                       onChange={(e) => setPhoto({ ...photo, [kind]: e.target.files?.[0] ?? null })} /></label>
              <span className="text-xs text-slate-500">{f.reference_path ? f.reference_path.split('/').pop() : ''}</span>
              <label><input type="checkbox" checked={f.active} onChange={(e) => set('active', e.target.checked)} /> {t('col.active')}</label>
              <label>{t('col.sort')}
                <input type="number" value={f.sort} onChange={(e) => set('sort', e.target.value)} className="ml-2 w-20 rounded border px-2 py-1" /></label>
              <div className="col-span-2 flex gap-2">
                <button className="rounded bg-sky-700 px-4 py-1 text-white" onClick={() => save(kind)}>{editing[kind] ? t('save') : t('add')}</button>
                {editing[kind] && <button className="rounded border px-3 py-1" onClick={() => { setForm({ ...form, [kind]: { ...EMPTY } }); setEditing({ ...editing, [kind]: false }); }}>{t('cancel')}</button>}
              </div>
            </div>
          </section>);
      })}
    </div>
  );
}

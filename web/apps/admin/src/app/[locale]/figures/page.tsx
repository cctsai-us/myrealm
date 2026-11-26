'use client';
// 主要人物: list, create (the server makes the id), edit the name in zh-TW / en / ja and the title, historical /
// design / reference images as JSON, full-body image and the chest-up crop; lists the events showing this person.
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';

type T = { zh?: string | null; en?: string | null; ja?: string | null };
type Fig = { id: string; name: T; title: T; full: Img | null; bust_crop: Crop | null;
             historical?: object; design?: object; reference_images?: object[];
             events?: { site: string; site_name: T; event_id: string; no: number; title: T }[] };
const LANGS = ['zh', 'en', 'ja'] as const;                           // every figure has all three names
const JSON_KEYS = ['historical', 'design', 'reference_images'] as const;   // edited as JSON text

export default function FiguresPage() {
  const t = useTranslations('era');                                  // labels
  const [rows, setRows] = useState<Fig[]>([]);                       // list
  const [cur, setCur] = useState<Fig | null>(null);                  // being edited
  const [txt, setTxt] = useState<Record<string, string>>({});        // JSON text boxes
  const [error, setError] = useState('');                            // last API error
  const [newName, setNewName] = useState<T>({});                     // new figure's names

  const load = useCallback(() => { api<Fig[]>('/figures').then(setRows).catch((e) => setError(e.message)); }, []);
  useEffect(() => { load(); }, [load]);                              // on open

  const show = (f: Fig) => {                                         // put a full row on screen
    setCur(f); setError('');
    setTxt(Object.fromEntries(JSON_KEYS.map((k) => [k, JSON.stringify(f[k], null, 2)])));   // editable text
  };
  const open = (id: string) => api<Fig>(`/figures/${id}`).then(show).catch((e) => setError(e.message));
  const patch = (d: object) => cur && api<Fig>(`/figures/${cur.id}`, { method: 'PATCH', body: JSON.stringify(d) })
    .then((f) => { show(f); load(); }).catch((e) => setError(e.message));   // save + refresh
  const create = () => api<Fig>('/figures', { method: 'POST', body: JSON.stringify({ name: newName }) })
    .then((f) => { setNewName({}); show(f); load(); }).catch((e) => setError(e.message));   // id from the server
  const saveJson = (k: (typeof JSON_KEYS)[number]) => {             // one JSON box
    try { patch({ [k]: JSON.parse(txt[k]) }); } catch { setError(t('badJson')); }   // must parse
  };

  return (
    <div>
    <Breadcrumbs items={[{ label: t('figures'), href: '/figures' }, ...(cur ? [{ label: cur.name.zh ?? cur.id }] : [])]} />
    <div className="grid gap-4 text-sm md:grid-cols-[260px_1fr]">
      <div className="space-y-2">
        <h1 className="text-lg font-bold">{t('figures')}</h1>
        {rows.map((f) => <button key={f.id} onClick={() => open(f.id)}
                                 className={`block w-full rounded px-2 py-1 text-left ${cur?.id === f.id ? 'bg-slate-800 text-white' : 'bg-white border'}`}>{f.name.zh} <span className="text-xs">{f.name.en}</span></button>)}
        <div className="space-y-1 rounded border bg-white p-2">
          {LANGS.map((l) => <input key={l} value={newName[l] ?? ''} placeholder={t(`lang.${l}`)}
                                   onChange={(e) => setNewName({ ...newName, [l]: e.target.value })} className="block w-full rounded border px-2 py-1" />)}
          <button disabled={!newName.zh} onClick={create} className="rounded bg-slate-800 px-3 py-0.5 text-white disabled:opacity-40">{t('addFigure')}</button>
        </div>
      </div>
      <div className="space-y-3">
        {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}
        {cur && <>
          <div className="grid gap-2 md:grid-cols-4">
            {LANGS.map((l) => (
              <label key={l}>{t(`lang.${l}`)}
                <input key={cur.id + l} defaultValue={cur.name[l] ?? ''} onBlur={(e) => e.target.value !== (cur.name[l] ?? '') && patch({ name: { ...cur.name, [l]: e.target.value } })}
                       className="mt-1 block w-full rounded border px-2 py-1" />
              </label>))}
            <label>{t('figureTitle')}
              <input key={cur.id + 't'} defaultValue={cur.title.zh ?? ''} onBlur={(e) => patch({ title: { ...cur.title, zh: e.target.value } })} className="mt-1 block w-full rounded border px-2 py-1" />
            </label>
          </div>
          <div className="font-mono text-xs text-slate-400">id {cur.id}</div>
          <div className="grid gap-3 md:grid-cols-2">
            <div>
              <div className="mb-1">{t('fullBody')}</div>
              <AssetPicker kind="figure" value={cur.full} onChange={(a) => patch({ full_asset_id: a })} />
              {cur.full && <CropBox img={cur.full} crop={cur.bust_crop} aspect={1} onSave={(c) => patch({ bust_crop: c })} />}
              <div className="mt-2 text-xs text-slate-500">{t('appearsIn')}：{cur.events?.map((e) => `${e.site_name.zh} ${e.no}. ${e.title.zh}`).join('、') || '—'}</div>
            </div>
            <div className="space-y-2">
              {JSON_KEYS.map((k) => (
                <label key={k} className="block">{t(`json.${k}`)}
                  <textarea rows={8} value={txt[k] ?? ''} onChange={(e) => setTxt({ ...txt, [k]: e.target.value })} className="mt-1 block w-full rounded border px-2 py-1 font-mono text-xs" />
                  <button onClick={() => saveJson(k)} className="mt-1 rounded bg-slate-800 px-3 py-0.5 text-white">{t('save')}</button>
                </label>))}
            </div>
          </div>
        </>}
      </div>
    </div>
    </div>
  );
}

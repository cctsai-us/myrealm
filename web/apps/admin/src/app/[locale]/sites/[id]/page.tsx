'use client';
// One site: name / date / summary / letter / clue, scene + crop, live switch; boss, maids, thieves as JSON;
// its events: title, date, altered, prefer, mission fee, sources + verified, risks, repair costs per level,
// repair lines, pages (kind, scene source file, picture + crop, figures, narrative) with a phone preview.
// Texts carry a status (null = not written, draft, approved by CC); an event goes live only with approved texts.
import { useParams } from 'next/navigation';
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page
import AssetPicker, { type Img } from '@/components/AssetPicker';
import CropBox, { type Crop } from '@/components/CropBox';
import PhonePreview, { type Fig } from '@/components/PhonePreview';

type T = { zh?: string | null; en?: string | null; status?: string | null };
type Scene = { source?: string | null; source_url?: string | null; license?: string | null; generated?: string | null };
type Page = { kind: 'time_place' | 'history' | 'rift'; scene: Scene; scene_asset_id: string | null;
              image: Img | null; scene_crop: Crop | null; figure_ids: string[]; narrative: T };
type Ev = { id: string; no: number; title: T; date: string | null; altered: T; prefer: string | null; repair_lines: T[];
            mission_fee: number | null; sources: { title: string; url?: string | null; note?: string | null }[]; verified: boolean;
            risks: { text: T; character_ids: string[] }[]; live: boolean; pages: Page[]; repair_costs: number[] };
type Site = { id: string; code: string; no: number; name: T; date: { calendar?: string; from?: string; to?: string };
              region: string; summary: T; letter: T; clue: T; boss: object | null; maids: object; thieves: object;
              scene: Img | null; scene_crop: Crop | null; live: boolean; era: { code: string; name: T }; events: Ev[] };

const PHONE = 1290 / 2796;                                           // spec proposal: 9:19.5 frame

export default function SiteEditor() {
  const t = useTranslations('era');                                  // labels
  const { id } = useParams<{ id: string }>();                        // site id
  const [s, setS] = useState<Site | null>(null);                     // the tree
  const [figs, setFigs] = useState<Fig[]>([]);                       // for names and busts
  const [error, setError] = useState('');                            // last API error

  const load = useCallback(() => {                                   // read everything
    api<Site>(`/sites/by-id/${id}`).then((x) => { setS(x); setError(''); }).catch((e) => setError(e.message));
    api<Fig[]>('/figures').then(setFigs).catch(() => {});
  }, [id]);
  useEffect(() => { load(); }, [load]);                              // on open

  const call = (path: string, method: string, body: unknown) =>     // write, then reload
    api(path, { method, body: JSON.stringify(body) }).then(load).catch((e) => setError(e.message));

  if (!s) return <div className="text-sm text-slate-500">{error || t('loading')}</div>;   // first load
  const P = `/sites/by-id/${s.id}`;                                  // this site's API path
  const patch = (d: object) => call(P, 'PATCH', d);                  // one field at a time

  return (
    <div className="space-y-6 text-sm">
      <Breadcrumbs items={[{ label: t('title'), href: '/sites' }, { label: s.era.name.zh ?? s.era.code, href: `/sites?era=${s.era.code}` },
                           { label: `${s.no}. ${s.name.zh ?? s.code}` }]} />
      <h1 className="text-lg font-bold">{s.no}. {s.name.zh} <span className="font-mono text-slate-500">{s.code}</span></h1>
      {error && <div className="rounded bg-red-50 p-2 text-red-700">{error}</div>}

      <section className="grid gap-3 rounded border bg-white p-3 md:grid-cols-2">
        <TextField label={t('name')} value={s.name} langs={['zh', 'en']} onSave={(v) => patch({ name: v })} />
        <label className="block">{t('date')}
          <div className="mt-1 flex gap-1">
            {(['from', 'to'] as const).map((k) => (
              <input key={k} defaultValue={s.date[k] ?? ''} placeholder={t(k)} className="w-24 rounded border px-2 py-1"
                     onBlur={(e) => e.target.value !== (s.date[k] ?? '') && patch({ date: { ...s.date, [k]: e.target.value } })} />))}
          </div>
        </label>
        <TextField label={t('summary')} value={s.summary} onSave={(v) => patch({ summary: v })} />
        <TextField label={t('clue')} value={s.clue} onSave={(v) => patch({ clue: v })} />
        <TextField label={t('letter')} value={s.letter} area onSave={(v) => patch({ letter: v })} />
        <div>
          <div className="mb-1">{t('scene')}</div>
          <AssetPicker kind="scene" value={s.scene} onChange={(a) => patch({ scene_asset_id: a })} />
          {s.scene && <CropBox img={s.scene} crop={s.scene_crop} aspect={PHONE} onSave={(c) => patch({ scene_crop: c })} />}
        </div>
        <JsonField label={t('boss')} value={s.boss} onSave={(v) => patch({ boss: v })} />
        <JsonField label={t('maids')} value={s.maids} onSave={(v) => patch({ maids: v })} />
        <JsonField label={t('thieves')} value={s.thieves} onSave={(v) => patch({ thieves: v })} />
        <div className="flex items-end">
          <button onClick={() => call(`${P}/live`, 'POST', { live: !s.live })}
                  className={`rounded px-3 py-1 text-white ${s.live ? 'bg-red-700' : 'bg-green-700'}`}>{s.live ? t('goOffline') : t('goLive')}</button>
        </div>
      </section>

      {s.events.map((e) => <EventEditor key={e.id} e={e} figs={figs} call={call} />)}
    </div>
  );
}

function Status({ value, onChange }: { value?: string | null; onChange: (s: string | null) => void }) {
  const t = useTranslations('era');                                  // labels
  const color = value === 'approved' ? 'text-green-700' : value === 'draft' ? 'text-amber-700' : 'text-slate-400';   // at a glance
  return (
    <select value={value ?? ''} onChange={(e) => onChange(e.target.value || null)} className={`ml-2 rounded border px-1 text-xs ${color}`}>
      <option value="">{t('status_.none')}</option>
      <option value="draft">{t('status_.draft')}</option>
      <option value="approved">{t('status_.approved')}</option>
    </select>                                                       // null / draft / approved
  );
}

function TextField({ label, value, onSave, area, langs = ['zh'], status }: { label: string; value: T; onSave: (v: T) => void;
                                                                     area?: boolean; langs?: ('zh' | 'en')[]; status?: boolean }) {
  const [v, setV] = useState<T>(value ?? {});                        // local edit
  useEffect(() => setV(value ?? {}), [value]);                       // reload from the server
  const save = () => JSON.stringify(v) !== JSON.stringify(value ?? {}) && onSave(v);   // only when changed
  return (
    <label className="block">{label}
      {status && <Status value={v.status} onChange={(st) => { const n = { ...v, status: st }; setV(n); onSave(n); }} />}
      {langs.map((l) => area
        ? <textarea key={l} rows={6} value={v[l] ?? ''} onChange={(e) => setV({ ...v, [l]: e.target.value })} onBlur={save} className="mt-1 block w-full rounded border px-2 py-1" />
        : <input key={l} value={v[l] ?? ''} placeholder={l} onChange={(e) => setV({ ...v, [l]: e.target.value })} onBlur={save} className="mt-1 block w-full rounded border px-2 py-1" />)}
    </label>                                                         // saved when the field loses focus
  );
}

function JsonField({ label, value, onSave }: { label: string; value: unknown; onSave: (v: never) => void }) {
  const t = useTranslations('era');                                  // labels
  const [txt, setTxt] = useState(JSON.stringify(value, null, 2));    // editable text
  const [bad, setBad] = useState(false);                             // invalid JSON
  useEffect(() => setTxt(JSON.stringify(value, null, 2)), [value]);  // reload from the server
  const save = () => { try { onSave(JSON.parse(txt) as never); setBad(false); } catch { setBad(true); } };   // must parse
  return (
    <details className="block">
      <summary className="cursor-pointer">{label}</summary>
      <textarea rows={10} value={txt} onChange={(e) => setTxt(e.target.value)} className="mt-1 block w-full rounded border px-2 py-1 font-mono text-xs" />
      {bad && <div className="text-xs text-red-700">{t('badJson')}</div>}
      <button onClick={save} className="mt-1 rounded bg-slate-800 px-3 py-0.5 text-white">{t('save')}</button>
    </details>
  );
}

function EventEditor({ e, figs, call }: { e: Ev; figs: Fig[]; call: (p: string, m: string, b: unknown) => Promise<unknown> }) {
  const t = useTranslations('era');                                  // labels
  const [pages, setPages] = useState<Page[]>(e.pages);               // edited pages
  const [levels, setLevels] = useState(e.repair_costs);              // edited coins per level
  const [sources, setSources] = useState(e.sources);                 // edited sources
  const [risks, setRisks] = useState(e.risks);                       // edited risks
  const [preview, setPreview] = useState(false);                     // phone preview open
  useEffect(() => { setPages(e.pages); setLevels(e.repair_costs); setSources(e.sources); setRisks(e.risks); }, [e]);
  const P = `/events/${e.id}`;                                       // this event's API path
  const setPage = (i: number, d: Partial<Page>) => setPages(pages.map((p, j) => (j === i ? { ...p, ...d } : p)));   // edit one
  const move = (i: number, by: number) => { const n = [...pages]; const [p] = n.splice(i, 1); n.splice(i + by, 0, p); setPages(n); };
  const savePages = () => call(`${P}/pages`, 'PUT', { pages: pages.map(({ image, ...p }) => p) });   // image is view-only
  const figName = (id: string) => figs.find((f) => f.id === id)?.name.zh ?? id;   // id -> name

  return (
    <section className="space-y-3 rounded border bg-white p-3">
      <div className="flex items-center gap-3">
        <h2 className="font-bold">{e.no}. {e.title.zh}</h2>
        <span>{e.live ? t('isLive') : t('offline')}</span>
        <button onClick={() => setPreview(true)} className="ml-auto rounded border px-3 py-1">{t('preview')}</button>
        <button onClick={() => call(`${P}/live`, 'POST', { live: !e.live })}
                className={`rounded px-3 py-1 text-white ${e.live ? 'bg-red-700' : 'bg-green-700'}`}>{e.live ? t('goOffline') : t('goLive')}</button>
      </div>
      <div className="grid gap-3 md:grid-cols-3">
        <TextField label={t('eventTitle')} value={e.title} status onSave={(v) => call(P, 'PATCH', { title: v })} />
        <TextField label={t('altered')} value={e.altered} status onSave={(v) => call(P, 'PATCH', { altered: v })} />
        <label className="block">{t('date')}
          <input defaultValue={e.date ?? ''} onBlur={(x) => x.target.value !== (e.date ?? '') && call(P, 'PATCH', { date: x.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1" />
        </label>
        <label className="block">{t('prefer')}
          <select value={e.prefer ?? ''} onChange={(x) => call(P, 'PATCH', { prefer: x.target.value || null })} className="mt-1 block w-full rounded border px-2 py-1">
            <option value="">—</option>
            {(['strength', 'intelligence', 'endurance'] as const).map((a) => <option key={a} value={a}>{t(`attr.${a}`)}</option>)}
          </select>
        </label>
        <label className="block">{t('missionCost')}
          <input type="number" min={0} defaultValue={e.mission_fee ?? ''} onBlur={(x) => call(P, 'PATCH', { mission_fee: x.target.value === '' ? null : Number(x.target.value) })} className="mt-1 block w-full rounded border px-2 py-1" />
        </label>
        <label className="flex items-end gap-2">
          <input type="checkbox" checked={e.verified} onChange={(x) => call(P, 'PATCH', { verified: x.target.checked })} />{t('verified')}
        </label>
      </div>

      <div>
        <div className="mb-1 font-bold">{t('pages')}</div>
        {pages.map((p, i) => (
          <div key={i} className="mb-2 grid gap-2 rounded border p-2 md:grid-cols-[220px_1fr]">
            <div>
              <AssetPicker kind="scene" value={p.image} onChange={(a, img) => setPage(i, { scene_asset_id: a, image: img })} />
              {p.image && <CropBox img={p.image} crop={p.scene_crop} aspect={PHONE} onSave={(c) => setPage(i, { scene_crop: c })} />}
            </div>
            <div className="space-y-1">
              <div className="flex gap-2">
                <span className="font-bold">{i + 1}.</span>
                <select value={p.kind} onChange={(x) => setPage(i, { kind: x.target.value as Page['kind'] })} className="rounded border px-1">
                  {(['time_place', 'history', 'rift'] as const).map((k) => <option key={k} value={k}>{t(`kind.${k}`)}</option>)}
                </select>
                <input value={p.scene?.source ?? ''} onChange={(x) => setPage(i, { scene: { ...p.scene, source: x.target.value || null } })} placeholder={t('sceneFile')} className="w-28 rounded border px-1 font-mono" />
                {p.scene?.generated && <span className="font-mono text-xs text-slate-500">→ {p.scene.generated}</span>}
                <Status value={p.narrative.status} onChange={(st) => setPage(i, { narrative: { ...p.narrative, status: st } })} />
                <button disabled={i === 0} onClick={() => move(i, -1)}>↑</button>
                <button disabled={i === pages.length - 1} onClick={() => move(i, 1)}>↓</button>
                <button onClick={() => setPages(pages.filter((_, j) => j !== i))} className="ml-auto text-red-600">{t('remove')}</button>
              </div>
              <textarea rows={3} value={p.narrative.zh ?? ''} onChange={(x) => setPage(i, { narrative: { ...p.narrative, zh: x.target.value } })}
                        placeholder={t('narrative')} className="w-full rounded border px-2 py-1" />
              <div className="flex flex-wrap items-center gap-1">
                {p.figure_ids.map((c) => (
                  <span key={c} className="rounded bg-slate-100 px-2">{figName(c)}
                    <button onClick={() => setPage(i, { figure_ids: p.figure_ids.filter((x) => x !== c) })} className="ml-1 text-red-600">×</button></span>))}
                <select value="" onChange={(x) => x.target.value && setPage(i, { figure_ids: [...p.figure_ids, x.target.value] })} className="rounded border px-1">
                  <option value="">{t('addCharacter')}</option>
                  {figs.filter((f) => !p.figure_ids.includes(f.id)).map((f) => <option key={f.id} value={f.id}>{f.name.zh}</option>)}
                </select>
              </div>
            </div>
          </div>))}
        <div className="flex gap-2">
          <button onClick={() => setPages([...pages, { kind: 'history', scene: {}, scene_asset_id: null, image: null, scene_crop: null, figure_ids: [], narrative: {} }])}
                  className="rounded border px-3 py-1">{t('addPage')}</button>
          <button onClick={savePages} className="rounded bg-slate-800 px-3 py-1 text-white">{t('savePages')}</button>
        </div>
      </div>

      <div className="grid gap-4 md:grid-cols-[220px_1fr]">               {/* coins | sources, then risks full width */}
        <div>
          <div className="mb-1 font-bold">{t('levels')}</div>
          {levels.map((c, i) => (
            <div key={i} className="mb-1 flex gap-2">
              <span className="w-12">{t('level', { n: i + 1 })}</span>
              <input type="number" min={0} value={c} onChange={(x) => setLevels(levels.map((y, j) => (j === i ? Number(x.target.value) || 0 : y)))} className="w-28 rounded border px-2" />
              <button onClick={() => setLevels(levels.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setLevels([...levels, 0])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { repair_costs: levels })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
          <div className="mt-1 text-xs text-slate-500">{t('levelsHint')}</div>
        </div>
        <div>
          <div className="mb-1 font-bold">{t('sources')}</div>
          {sources.map((x, i) => (
            <div key={i} className="mb-1 flex gap-1">
              <input value={x.title} placeholder={t('sourceTitle')} onChange={(y) => setSources(sources.map((z, j) => (j === i ? { ...z, title: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <input value={x.url ?? ''} placeholder="URL" onChange={(y) => setSources(sources.map((z, j) => (j === i ? { ...z, url: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <input value={x.note ?? ''} placeholder={t('note')} onChange={(y) => setSources(sources.map((z, j) => (j === i ? { ...z, note: y.target.value } : z)))} className="flex-1 rounded border px-1" />
              <button onClick={() => setSources(sources.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setSources([...sources, { title: '', url: '', note: '' }])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { sources: sources.map((x) => ({ title: x.title, url: x.url || null, note: x.note || null })) })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
        </div>
        <div className="md:col-span-2">
          <div className="mb-1 font-bold">{t('risks')}</div>
          {risks.map((x, i) => (
            <div key={i} className="mb-1 flex items-center gap-1">
              <input value={x.text.zh ?? ''} placeholder={t('riskText')} onChange={(y) => setRisks(risks.map((z, j) => (j === i ? { ...z, text: { ...z.text, zh: y.target.value } } : z)))} className="flex-1 rounded border px-1" />
              <Status value={x.text.status} onChange={(st) => setRisks(risks.map((z, j) => (j === i ? { ...z, text: { ...z.text, status: st } } : z)))} />
              <button onClick={() => setRisks(risks.filter((_, j) => j !== i))} className="text-red-600">×</button>
            </div>))}
          <button onClick={() => setRisks([...risks, { text: {}, character_ids: [] }])} className="rounded border px-2">＋</button>
          <button onClick={() => call(P, 'PATCH', { risks })} className="ml-2 rounded bg-slate-800 px-3 text-white">{t('save')}</button>
        </div>
      </div>

      <div>
        <div className="mb-1 font-bold">{t('repairLines')}</div>
        {e.repair_lines.map((l, i) => (
          <div key={i} className="mb-1 flex items-center">
            <input defaultValue={l.zh ?? ''} placeholder={t('level', { n: i + 1 })} className="block w-full rounded border px-2 py-1"
                   onBlur={(x) => x.target.value !== (l.zh ?? '') && call(P, 'PATCH', { repair_lines: e.repair_lines.map((y, j) => (j === i ? { ...y, zh: x.target.value } : y)) })} />
            <Status value={l.status} onChange={(st) => call(P, 'PATCH', { repair_lines: e.repair_lines.map((y, j) => (j === i ? { ...y, status: st } : y)) })} />
          </div>))}
      </div>

      {preview && <PhonePreview pages={pages} figs={figs} onClose={() => setPreview(false)} />}
    </section>
  );
}

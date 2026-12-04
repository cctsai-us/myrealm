'use client';                                                        // inputs in the browser
// SchemaForm (owner 12-04): inputs generated from a data template (templates/**/*.json): "int"/"float" number,
// "#hex" colour, "bool" checkbox, "[a,b]" one box each, "str|null" text (empty = null), [item] rows, "<key>" free keys.
// Label = the field name + the template's note (the text inside （）). Reusable by any page with a template.
type J = any;                                                        // JSON value (template or data)
const head = (s: string) => s.split('（')[0], note = (s: string) => (s.match(/（(.*)）/) || [])[1] ?? '';   // type part; note
const blank = (spec: J): J => typeof spec === 'string' ? (head(spec).includes('null') ? null : head(spec) === 'bool' ? false
  : head(spec).startsWith('[') ? head(spec).slice(1, -1).split(',').map(() => 0) : head(spec) === '#hex' ? '#000000'
  : head(spec).startsWith('str') ? '' : 0) : Array.isArray(spec) ? [] : Object.fromEntries(Object.entries(spec)
  .filter(([k]) => k !== '<key>').map(([k, s]) => [k, blank(s)]));   // a new row / key: the template's empty value
const inp = 'rounded border px-2 py-1';                              // one look for every input

function One({ t, v, set }: { t: string; v: J; set: (x: J) => void }) {   // one typed word
  if (t === 'bool') return <input type="checkbox" checked={!!v} onChange={(e) => set(e.target.checked)} />;
  if (t === '#hex') return <input type="color" value={v ?? '#000000'} onChange={(e) => set(e.target.value)} />;
  if (t === 'int' || t === 'float') return <input className={`${inp} w-24`} type="number" step={t === 'int' ? 1 : 'any'}
    value={v ?? ''} onChange={(e) => set(e.target.value === '' ? null : Number(e.target.value))} />;
  return <input className={`${inp} w-64`} value={v ?? ''} onChange={(e) => set(e.target.value === '' && t.includes('null') ? null : e.target.value)} />;
}

const summary = (v: J) => (v && typeof v === 'object' && 'n' in v ? `${v.n}×${v.n}` : String(v ?? '—'));   // heights: n×n; else the value
type P = { spec: J; v: J; set: (x: J) => void; path: string; ro: string[] };   // + where we are, the read-only paths

function Field({ spec, v, set, path, ro }: P) {                      // any template node
  if (ro.includes(path)) return <span className="text-sm text-slate-500">{summary(v)}</span>;   // written by a script: shown, sent back as is
  if (typeof spec === 'string') { const h = head(spec);              // a leaf
    if (h.startsWith('[')) return <span className="space-x-1">{h.slice(1, -1).split(',').map((t, i) =>   // [int,int]
      <One key={i} t={t} v={(v ?? [])[i]} set={(x) => set(Object.assign([...(v ?? [])], { [i]: x }))} />)}</span>;
    return <One t={h.replace('|null', '').replace('str|', '')} v={v} set={set} />; }
  if (Array.isArray(spec)) return <div className="space-y-1">{(v ?? []).map((x: J, i: number) =>   // rows
    <div key={i} className="flex gap-2"><Field spec={spec[0]} v={x} path={`${path}[${i}]`} ro={ro} set={(y) => set((v as J[]).map((z, j) => (j === i ? y : z)))} />
      <button onClick={() => set((v as J[]).filter((_, j) => j !== i))}>✕</button></div>)}
    <button className="text-blue-600" onClick={() => set([...(v ?? []), blank(spec[0])])}>＋</button></div>;
  const free = '<key>' in spec, keys = free ? Object.keys(v ?? {}) : Object.keys(spec);   // free keys or the template's
  const rows = keys.map((k) => { const s = free ? spec['<key>'] : spec[k], at = path ? `${path}.${k}` : k;
    const f = <Field spec={s} v={(v ?? {})[k]} path={at} ro={ro} set={(x) => set({ ...(v ?? {}), [k]: x })} />;
    if (!path) return <details key={k} className="rounded border p-2"><summary className="cursor-pointer font-medium">{k}</summary><div className="mt-2">{f}</div></details>;   // top level: folds
    return <div key={k} className="flex flex-wrap items-start gap-2"><span className="w-48 shrink-0 text-sm">{k}
      {typeof s === 'string' && note(s) && <><br /><small className="text-slate-500">{note(s)}</small></>}</span>{f}</div>; });
  return <div className={path ? 'space-y-1 border-l pl-3' : 'space-y-2'}>{rows}
    {free && <input className={`${inp} w-32`} placeholder="＋ key" onKeyDown={(e) => { const k = (e.target as HTMLInputElement).value;
      if (e.key === 'Enter' && k) set({ ...(v ?? {}), [k]: blank(spec['<key>']) }); }} />}</div>;
}

export default function SchemaForm({ spec, value, skip = [], readonly = [], onChange }: { spec: J; value: J; skip?: string[]; readonly?: string[]; onChange: (v: J) => void }) {
  return <Field spec={Object.fromEntries(Object.entries(spec).filter(([k]) => !skip.includes(k)))} v={value} path="" ro={readonly}
    set={(x) => onChange({ ...value, ...x })} />;
}

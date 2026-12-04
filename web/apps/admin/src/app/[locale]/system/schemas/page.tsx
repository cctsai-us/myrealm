'use client';                                                        // runs in the browser (state, clicks)
// 系統 › 資料範本 (owner 12-03): read-only. Left: templates by folder; right: the chosen one's field tree + the data files
// that follow it (same-name rule). Never writes (owner: never touch templates).
import { useEffect, useState, type ReactNode } from 'react';         // state + load on open
import { useTranslations } from 'next-intl';                         // all text from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 系統 › 資料範本

type One = { path: string; schema: unknown; data_files: string[] };  // controller/schema.get()

export default function SchemasPage() {
  const t = useTranslations('schemas');                              // page labels
  const [files, setFiles] = useState<string[]>([]);                  // every template path
  const [one, setOne] = useState<One | null>(null);                  // the open one
  const [msg, setMsg] = useState('');                                // last error
  const open = (p: string) => api<One>(`/schemas/${p}`).then(setOne).catch((e) => setMsg((e as Error).message));   // load one
  useEffect(() => { api<{ files: string[] }>('/schemas').then((r) => setFiles(r.files)).catch((e) => setMsg((e as Error).message)); }, []);   // once
  const dir = (f: string) => (f.includes('/') ? f.slice(0, f.lastIndexOf('/')) : '');   // folder ('' = root)
  const dirs = [...new Set(files.map(dir))];                         // folders in order
  const node = (v: unknown, k: string, key: string): ReactNode => {  // one field: name + type/note; children indented
    if (typeof v === 'string' && v.startsWith('templates/') && v.endsWith('.json'))   // a reference to another template -> link
      return <div key={key}>{k ? <b>{k}</b> : null}{k ? '：' : ''}<button className="text-sky-700 underline" onClick={() => open(v.slice(10))}>{v}</button></div>;
    if (Array.isArray(v)) return <div key={key}>{k ? <b>{k}</b> : null} <span className="text-slate-400">[ ]</span>   {/* a list: its item shape */}
      <div className="ml-4 border-l pl-2">{v.map((x, i) => node(x, '', `${key}.${i}`))}</div></div>;
    if (v && typeof v === 'object') return <div key={key}>{k ? <b>{k}</b> : null}   {/* an object: its fields */}
      <div className={k ? 'ml-4 border-l pl-2' : ''}>{Object.entries(v).map(([a, b]) => node(b, a, `${key}.${a}`))}</div></div>;
    return <div key={key}>{k ? <b>{k}</b> : null}{k ? '：' : ''}<span className="text-slate-600">{String(v)}</span></div>;   // "str（說明）"
  };
  return (
    <div className="space-y-3">
      <Breadcrumbs />   {/* 後台 › 系統 › 資料範本 */}
      {msg ? <p className="text-sm text-red-600">{msg}</p> : null}
      <div className="flex gap-6">
        <aside className="w-60 shrink-0 space-y-2 text-sm">{dirs.map((d) => <div key={d}>   {/* folders › files */}
          <div className="font-semibold">{d || t('root')}</div>
          {files.filter((f) => dir(f) === d).map((f) => <button key={f} onClick={() => open(f)}
            className={`ml-2 block text-left hover:underline ${one?.path === f ? 'font-bold text-sky-800' : ''}`}>{d ? f.slice(d.length + 1) : f}</button>)}
        </div>)}</aside>
        {one ? <section className="min-w-0 max-w-4xl text-sm">
          <h3 className="font-semibold">templates/{one.path}</h3>
          <p className="mt-1 text-xs text-slate-500">{t('data_files')}：{one.data_files.length ? one.data_files.join('、') : t('no_data')}</p>   {/* same-name data files */}
          <div className="mt-3 font-mono text-xs leading-6">{node(one.schema, '', 'r')}</div>
        </section> : <p className="text-sm text-slate-400">{t('pick')}</p>}
      </div>
    </div>
  );
}

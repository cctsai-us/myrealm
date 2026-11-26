'use client';
// 女僕池: every maid in the shared pool with her state (available / offered / taken).
import { useCallback, useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › section › page

type Maid = { id: string; archetype: string; registry_no: string; default_name?: string | null; image_seed: number;
              source_seed?: string | null; state: 'available' | 'offered' | 'taken'; created_at: number };
const STATES = ['', 'available', 'offered', 'taken'] as const;

export default function MaidsPage() {
  const t = useTranslations('maids');
  const [state, setState] = useState<(typeof STATES)[number]>('');               // '' = all
  const [rows, setRows] = useState<Maid[]>([]);
  const [error, setError] = useState('');

  const load = useCallback(() => {
    setError('');
    api<Maid[]>(`/maids?limit=1000${state ? `&state=${state}` : ''}`).then(setRows).catch((e) => setError(e.message));
  }, [state]);
  useEffect(() => { load(); }, [load]);

  return (
    <div>
      <Breadcrumbs items={[{ label: t('title') }]} />
      <h1 className="mb-3 text-lg font-bold">{t('title')}</h1>
      <div className="mb-3 flex gap-2">
        {STATES.map((s) => (
          <button key={s || 'all'} onClick={() => setState(s)}
                  className={`rounded px-3 py-1 text-sm ${s === state ? 'bg-slate-800 text-white' : 'bg-white border'}`}>
            {t(`state.${s || 'all'}`)}
          </button>))}
        <span className="ml-auto text-sm text-slate-500">{t('count', { n: rows.length })}</span>
      </div>
      {error && <div className="mb-3 rounded bg-red-50 p-2 text-sm text-red-700">{error}</div>}
      <table className="w-full bg-white text-sm">
        <thead className="text-left text-slate-500">
          <tr>{['registry', 'archetype', 'name', 'stateCol', 'created'].map((c) => <th key={c} className="border-b p-2">{t(c)}</th>)}</tr>
        </thead>
        <tbody>
          {rows.map((m) => (
            <tr key={m.id} className="border-b">
              <td className="p-2 font-mono">No.{m.registry_no}</td>
              <td className="p-2">{m.archetype}</td>
              <td className="p-2">{m.default_name || '—'}</td>
              <td className="p-2">{t(`state.${m.state}`)}</td>
              <td className="p-2">{new Date(m.created_at).toLocaleString()}</td>
            </tr>))}
        </tbody>
      </table>
      {rows.length === 0 && !error && <div className="mt-2 text-sm text-slate-500">{t('empty')}</div>}
    </div>
  );
}

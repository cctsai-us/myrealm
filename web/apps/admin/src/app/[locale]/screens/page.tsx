'use client';
// 遊戲畫面: every game screen (backend/data/screens/*.json, DB copy in settings), grouped by bottom tab; import; edit.
import Link from 'next/link';
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';
import Pager, { pageOf, usePageSize } from '@/components/Pager';                  // MyM8 › 遊戲畫面

type Screen = { code: string; name: Record<string, string>; tab: string; route: string; status: string;
                elements: unknown[]; texts: unknown[]; assets: { scope: string }[] };
const TABS = ['home', 'maids', 'battlefield', 'agency', 'more', 'other'];   // bottom tabs, in app order

export default function ScreensPage() {
  const t = useTranslations('screens');                              // labels
  const locale = useLocale();                                        // for links
  const lang = locale.replace('-', '_').toLowerCase();               // zh-TW -> zh_tw
  const [rows, setRows] = useState<Screen[]>([]);                    // every screen
  const [msg, setMsg] = useState('');
  const size = usePageSize();
  const [page, setPage] = useState(0);                                // last result

  const load = () => api<Screen[]>('/screens').then(setRows).catch((e) => setMsg((e as Error).message));
  useEffect(() => { load(); }, []);                                  // once

  const doImport = async () => {                                     // repo files -> DB
    try {
      const r = await api<{ imported: string[] }>('/screens/import', { method: 'POST' });
      setMsg(t('imported', { n: r.imported.length })); load();
    } catch (e) { setMsg((e as Error).message); }
  };

  return (
    <div>
      <div className="flex items-center justify-between">
        <Breadcrumbs items={[{ label: t('title') }]} />
        <button onClick={doImport} className="rounded bg-slate-800 px-3 py-1 text-sm text-white">{t('import')}</button>
      </div>
      {msg && <div className="my-2 rounded bg-slate-100 p-2 text-sm">{msg}</div>}
      {TABS.map((tab) => {                                           // one group per bottom tab
        const list = pageOf([...rows].sort((a, b) => TABS.indexOf(a.tab) - TABS.indexOf(b.tab)), page, size).filter((r) => r.tab === tab);
        if (!list.length) return null;
        return (
          <section key={tab} className="mt-4">
            <h2 className="mb-1 font-bold">{t(`tab.${tab}`)}</h2>
            <table className="w-fit bg-white text-sm">
              <thead className="text-left text-slate-500"><tr>
                {['name', 'route', 'status', 'counts', ''].map((c) => <th key={c} className="border-b p-2">{c && t(c === 'status' ? 'status.label' : c)}</th>)}</tr></thead>
              <tbody>
                {list.map((r) => (
                  <tr key={r.code} className="border-b">
                    <td className="p-2">{r.name[lang] || r.name.zh_tw}<span className="ml-2 font-mono text-xs text-slate-400">{r.code}</span></td>
                    <td className="p-2 font-mono text-xs">{r.route}</td>
                    <td className="p-2">{t(`status.${r.status}`)}</td>
                    <td className="p-2">{t('countsText', { e: r.elements.length, x: r.texts.length,
                      g: r.assets.filter((a) => a.scope === 'game').length, r: r.assets.filter((a) => a.scope === 'era').length })}</td>
                    <td className="p-2"><Link href={`/${locale}/screens/${r.code}`} className="rounded border px-3 py-1 hover:bg-slate-100">{t('edit')}</Link></td>
                  </tr>))}
              </tbody>
            </table>
          </section>); })}
      <Pager page={page} size={size} total={rows.length} onPage={setPage} />
      {!rows.length && !msg && <p className="mt-4 text-sm text-slate-500">{t('empty')}</p>}
    </div>
  );
}

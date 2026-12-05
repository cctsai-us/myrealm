'use client';
// 遊戲 › SIM (owner 12-04): every e2e / sim run (moved from 對戰 › 測試 › 測試報告); 檢視 = that run's own page.
import { useEffect, useState } from 'react';
import Link from 'next/link';                                         // drill down to one report
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import { kind, status, when, type RunRow } from '@/components/E2eReports';   // shared with the report page

export default function SimReports() {
  const t = useTranslations('battle');                               // the rep_* labels live there
  const locale = useLocale();
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [msg, setMsg] = useState('');
  const load = () => api<RunRow[]>('/e2e/runs').then(setRuns).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, []);
  const del = (run: string) => {                                     // the whole run folder, after a confirm
    if (!window.confirm(t('rep_confirm_delete', { run }))) return;
    api(`/e2e/runs/${run}`, { method: 'DELETE' }).then(load).catch((e) => setMsg(e.message));
  };

  return <div className="space-y-3">
    <Breadcrumbs />
    {msg && <div className="text-sm text-red-600">{msg}</div>}
    <table className="bg-white text-sm"><thead className="text-left text-slate-500"><tr>
      {['rep_id', 'rep_time', 'rep_kind', 'rep_result', 'rep_issues', 'rep_status', ''].map((h, i) => <th key={i} className="p-2">{h && t(h)}</th>)}</tr></thead>
      <tbody>{runs.map((r) => <tr key={r.run} className="border-t">
        <td className="p-2 font-mono">{r.id}</td><td className="p-2">{when(r.run)}</td><td className="p-2">{kind(t, r)}</td>
        <td className={`p-2 ${r.ok ? 'text-green-700' : 'text-red-600'}`}>{!r.has_report ? t('rep_none') : r.ok ? t('rep_ok') : t('rep_bad')}</td>
        <td className="p-2">{r.has_report ? t('rep_issue_n', { k: r.issues ?? 0, n: r.errors ?? 0 }) : '—'}</td>
        <td className={`p-2 ${r.reviewed ? 'text-green-700' : 'text-slate-500'}`}>{status(t, r.reviewed)}</td>
        <td className="space-x-2 p-2">
          <Link href={`/${locale}/game/sim/${r.run}`} className={`rounded border bg-white px-2 py-0.5 ${r.has_report ? '' : 'pointer-events-none opacity-40'}`}>{t('rep_view')}</Link>   {/* drill down */}
          <button className="rounded border bg-white px-2 py-0.5 text-red-600" onClick={() => del(r.run)}>{t('rep_delete')}</button></td></tr>)}</tbody></table>
  </div>;
}

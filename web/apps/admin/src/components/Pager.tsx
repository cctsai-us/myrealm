'use client';
// Paging for every admin list (owner 11-29): rows per page = setting admin_page_size (系統設定), read once per page load.
import { useEffect, useState } from 'react';
import { useTranslations } from 'next-intl';
import { api } from '@/lib/api';

let cached: Promise<number> | null = null;                           // one settings call per page load
export function usePageSize(): number {
  const [n, setN] = useState(50);                                    // until the setting arrives
  useEffect(() => {
    cached ??= api<{ value: number }>('/settings/admin_page_size').then((r) => Math.max(1, Number(r.value) || 50)).catch(() => 50);
    cached.then(setN);
  }, []);
  return n;
}

/** The rows of the current page (client-side paging of a list already in memory). */
export function pageOf<T>(rows: T[], page: number, size: number): T[] {
  return rows.slice(page * size, (page + 1) * size);
}

export default function Pager({ page, size, total, onPage }: { page: number; size: number; total: number; onPage: (p: number) => void }) {
  const t = useTranslations('pager');
  const last = Math.max(0, Math.ceil(total / size) - 1);
  if (total <= size) return <div className="my-2 text-sm text-slate-500">{t('total', { n: total })}</div>;
  return (
    <div className="my-2 flex items-center gap-2 text-sm">
      <button disabled={page === 0} onClick={() => onPage(0)} className="rounded border px-2 disabled:opacity-40">«</button>
      <button disabled={page === 0} onClick={() => onPage(page - 1)} className="rounded border px-2 disabled:opacity-40">‹</button>
      <span>{t('page', { p: page + 1, n: last + 1 })}</span>
      <button disabled={page >= last} onClick={() => onPage(page + 1)} className="rounded border px-2 disabled:opacity-40">›</button>
      <button disabled={page >= last} onClick={() => onPage(last)} className="rounded border px-2 disabled:opacity-40">»</button>
      <span className="text-slate-500">{t('total', { n: total })}</span>
    </div>
  );
}

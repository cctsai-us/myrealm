'use client';                                                        // runs in the browser (state, clicks)
// 遊戲 › 商城 › 帳務 (owner 12-03): real-money orders, newest first, filter by status (GET /admin/shop/orders).
import { useEffect, useState } from 'react';                         // state + load
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 遊戲 › 商城 › 帳務
import Pager, { usePageSize } from '@/components/Pager';             // the shared pager + page size
import { money, type Cur } from '@/lib/money';                       // minor units -> shown amount

type Row = { id: string; player: string; item: Record<string, string>; currency: string; amount: number; status: string;
             trade_no: string | null; created_at: number; paid_at: number | null; failed_at: number | null; refunded_at: number | null };
const STATUSES = ['created', 'paid', 'failed', 'refunded'] as const; // same list as controller/shop.STATUSES
const when = (ms: number | null) => (ms ? new Date(ms).toLocaleString() : '—');   // as the 玩家 page shows times

export default function AccountingPage() {
  const t = useTranslations('accounting');                           // this page's labels
  const m = useTranslations('menu');                                 // breadcrumb labels
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (item names)
  const size = usePageSize();                                        // rows per page (shared)
  const [status, setStatus] = useState<string | null>(null);         // null = every status
  const [page, setPage] = useState(1);
  const [d, setD] = useState<{ counts: Record<string, number>; rows: Row[] }>({ counts: {}, rows: [] });
  const [curs, setCurs] = useState<Cur[]>([]);                       // setting shop_currencies
  const [msg, setMsg] = useState('');                                // error
  useEffect(() => { api<{ value: Cur[] }>('/settings/shop_currencies').then((r) => setCurs(r.value ?? [])).catch(() => setCurs([])); }, []);
  useEffect(() => {                                                  // one page, again on filter / page change
    api<typeof d>(`/shop/orders?page=${page}&size=${size}${status ? `&status=${status}` : ''}`).then(setD).catch((e) => setMsg((e as Error).message));
  }, [status, page, size]);
  const all = Object.values(d.counts).reduce((a, b) => a + b, 0);   // every order
  const total = status ? d.counts[status] ?? 0 : all;                // rows for the pager
  const pick = (s: string | null) => { setStatus(s); setPage(1); }; // a filter starts at page 1
  return (
    <div className="space-y-4">
      <Breadcrumbs />   {/* 後台 › 遊戲 › 商城 › 帳務 */}
      {msg && <p className="text-sm text-red-700">{msg}</p>}         {/* API error */}
      <div className="flex gap-2">{[null, ...STATUSES].map((s) => (  // 全部 + one button per status, with its count
        <button key={s ?? 'all'} onClick={() => pick(s)} className={`rounded px-3 py-1 text-sm ${status === s ? 'bg-slate-800 text-white' : 'bg-slate-100'}`}>
          {t(s ?? 'all')}（{s ? d.counts[s] ?? 0 : all}）</button>))}</div>
      <table className="w-auto rounded border bg-white text-sm">   {/* owner 12-03: as wide as its columns, not the page */}
        <thead><tr className="text-left">{['created_at', 'id', 'player', 'item', 'amount', 'trade_no', 'status', 'done_at'].map((k) =>
          <th key={k} className="p-1">{t(k)}</th>)}</tr></thead>
        <tbody>{d.rows.map((o) => (
          <tr key={o.id} className="border-t">
            <td className="p-1">{when(o.created_at)}</td>
            <td className="p-1 font-mono text-xs">{o.id.slice(-12)}</td>   {/* the end of the uuid7 (the start is the time) */}
            <td className="p-1">{o.player}</td>
            <td className="p-1">{o.item[lang] || o.item.zh_tw || ''}</td>   {/* the name when it was bought */}
            <td className="p-1">{o.currency} {money(o.amount, curs.find((c) => c.code === o.currency))}</td>
            <td className="p-1 font-mono text-xs">{o.trade_no ?? '—'}</td>
            <td className="p-1">{t(o.status)}</td>
            <td className="p-1">{when(o.refunded_at ?? o.failed_at ?? o.paid_at)}</td>   {/* when it reached this status */}
          </tr>))}</tbody>
      </table>
      {d.rows.length === 0 && <p className="text-sm text-slate-500">{t('empty')}</p>}   {/* no orders until 綠界 is connected */}
      <Pager page={page} size={size} total={total} onPage={setPage} />
    </div>
  );
}

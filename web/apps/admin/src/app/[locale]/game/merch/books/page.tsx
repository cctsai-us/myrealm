'use client';                                                        // runs in the browser (state, clicks)
// 遊戲 › 商城 › 帳本 (owner 12-04): 對帳 of the central bank, player and maid books (GET /admin/books/check, read only).
// Per point kind: bank / players / maids / sum (0 = in sync); then every book or transfer that does not add up, in red.
import { useEffect, useState } from 'react';                         // state + load
import { useTranslations } from 'next-intl';                         // all text from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 遊戲 › 商城 › 帳本

type Kind = { kind: string; bank: number; player: number; maid: number; books: number; sum: number };
type Check = { ok: boolean; kinds: Kind[];
  book_vs_entries: { holder: string; holder_id: string | null; kind: string; balance: number; entries: number }[];
  book_vs_ledger: { player_id: string; kind: string; book: number; ledger: number }[];
  broken_transfers: { transfer_id: string; entries: number; sum: number }[] };
const n = (v: number) => v.toLocaleString();                         // 1,234
const td = 'p-2 text-right font-mono';                               // number cells

export default function BooksPage() {
  const t = useTranslations('books');                                // this page's labels
  const [c, setC] = useState<Check | null>(null);                    // the last check
  const [names, setNames] = useState<Record<string, string>>({});    // point kind -> its name
  const [msg, setMsg] = useState('');                                // error
  const run = () => { setMsg(''); api<Check>('/books/check').then(setC).catch((e) => setMsg((e as Error).message)); };
  useEffect(() => {
    run();                                                           // one check on open
    api<{ key: string; name: string }[]>('/point-kinds').then((r) => setNames(Object.fromEntries(r.map((k) => [k.key, k.name])))).catch(() => {});
  }, []);
  const bad = 'bg-red-50 text-red-700';                              // what does not add up
  const List = ({ title, head, rows }: { title: string; head: string[]; rows: (string | number | null)[][] }) => rows.length ? (
    <section className="space-y-1"><h2 className="font-semibold text-red-700">{title}</h2>
      <table className="w-fit rounded border bg-white text-sm"><thead><tr>{head.map((h) => <th key={h} className="p-2 text-left">{h}</th>)}</tr></thead>
        <tbody>{rows.map((r, i) => <tr key={i} className={`border-t ${bad}`}>{r.map((v, j) => <td key={j} className="p-2 font-mono">{typeof v === 'number' ? n(v) : v ?? '—'}</td>)}</tr>)}</tbody></table></section>) : null;

  return <div className="space-y-4"><Breadcrumbs />
    <p className="text-xs text-slate-500">{t('help')}</p>
    <div className="flex items-center gap-3">
      {c && <span data-testid="books-ok" className={`rounded px-2 py-1 text-sm ${c.ok ? 'bg-green-50 text-green-700' : bad}`}>{c.ok ? t('ok') : t('bad')}</span>}
      <button onClick={run} className="rounded bg-slate-800 px-3 py-1 text-white">{t('recheck')}</button>
      {msg && <span className="text-sm text-red-600">{msg}</span>}</div>
    <table className="w-fit rounded border bg-white text-sm"><thead><tr>
      {(['kind', 'bank', 'player', 'maid', 'sum', 'books'] as const).map((k) => <th key={k} className="p-2 text-left">{t(k)}</th>)}</tr></thead>
      <tbody>{(c?.kinds ?? []).map((k) => <tr key={k.kind} className={`border-t ${k.sum !== 0 ? bad : ''}`}>
        <td className="p-2">{names[k.kind] ?? k.kind} <span className="text-xs text-slate-400">{k.kind}</span></td>
        <td className={td}>{n(k.bank)}</td><td className={td}>{n(k.player)}</td><td className={td}>{n(k.maid)}</td>
        <td className={td}>{n(k.sum)}</td><td className={td}>{n(k.books)}</td></tr>)}</tbody></table>
    <List title={t('vs_entries')} head={[t('holder'), 'id', t('kind'), t('balance'), t('entries')]}
      rows={(c?.book_vs_entries ?? []).map((x) => [t(x.holder as 'bank'), x.holder_id, x.kind, x.balance, x.entries])} />
    <List title={t('vs_ledger')} head={[t('player'), t('kind'), t('book'), t('ledger')]}
      rows={(c?.book_vs_ledger ?? []).map((x) => [x.player_id, x.kind, x.book, x.ledger])} />
    <List title={t('broken')} head={['transfer_id', t('entries'), t('sum')]}
      rows={(c?.broken_transfers ?? []).map((x) => [x.transfer_id, x.entries, x.sum])} />
  </div>;
}

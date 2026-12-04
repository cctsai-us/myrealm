'use client';                                                        // state, clicks
// 建議移除 (owner 12-03): pictures the reviewer (Claude) flagged, one table; 保留 = never suggested again,
// 重畫 = the slot is drawn again and the old picture deleted (approved pictures are rejected first).
import { useCallback, useEffect, useState } from 'react';            // data, reload
import { useLocale, useTranslations } from 'next-intl';              // labels, names
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import HeadThumb from '@/components/HeadThumb';                     // small picture from the thumb API

type Flag = { id: string; asset_id: string | null; variant: string | null; figure_code: string | null; status: string | null;
  name: Name | null; reason: string; checked_at: number; state: string; decided_at: number | null;
  action: 'redraw' | 'delete' | 'none'; why: string | null;          // the row's button + why (owner 12-03)
  removed: number; approved: number };                                // 連帶刪除 (owner 12-03)
type Counts = { seen: number; flag: number; ok: number; left: number };   // the line above the table
const STATES = ['open', 'kept', 'redrawn', 'deleted', 'ok'];         // 待處理 / 已保留 / 已重畫 / 已刪除 / 合格
const when = (ms?: number | null) => (ms ? new Date(ms).toLocaleString('zh-TW', { timeZone: 'Asia/Taipei', hour12: false }) : '—');   // Taiwan time

export default function ImageChecks() {
  const t = useTranslations('recent');                               // labels (recent.chk.*)
  const c = useTranslations('chars');                                // shared status labels
  const lang = useLocale();                                          // page language
  const L = (n?: Name | null) => (n ? loc(n, lang) : '');            // name in the page language
  const [state, setState] = useState('open');                        // which list
  const [rows, setRows] = useState<Flag[]>([]);                      // the flags
  const [msg, setMsg] = useState('');                                // last result
  const [n, setN] = useState<Counts | null>(null);                   // 已看 / 建議移除 / 合格 / 還沒看
  const [big, setBig] = useState<Flag | null>(null);                 // the row shown large; null = no pop-up
  const load = useCallback(() => {
    api<Flag[]>(`/image-checks?state=${state}`).then(setRows).catch((e) => setMsg((e as Error).message));
    api<Counts>('/image-checks/counts').then(setN).catch((e) => setMsg((e as Error).message));   // with the list
  }, [state]);
  useEffect(() => { load(); }, [load]);                              // on open and when the list changes
  const act = async (f: Flag, what: 'keep' | 'redraw' | 'delete' | 'reopen') => {   // 保留 / 重畫 / 刪除 / 改回待處理
    try {
      if (what === 'redraw') {                                       // owner 12-03 (A): say what goes with it first
        const p = await api<{ removed: number; approved: number }>(`/image-checks/${f.id}/preview`);
        if (!window.confirm(t('chk.confirm', { n: p.removed, m: p.approved }))) return;
      }
      if (what === 'delete' && !window.confirm(t('chk.confirmDelete', { why: f.why ? t(`chk.why.${f.why}`) : '' }))) return;   // cannot be undone
      await api(`/image-checks/${f.id}/${what}`, { method: 'POST' });
      setMsg(t(`chk.done_${what}`, { v: f.variant ?? '' })); load();
    } catch (e) { setMsg((e as Error).message); }                    // the API's own message
  };
  return (
    <div className="space-y-2 text-sm">
      <div className="flex gap-2">{STATES.map((s) => (
        <button key={s} onClick={() => setState(s)} className={`rounded px-2 py-0.5 ${state === s ? 'bg-slate-700 text-white' : 'border'}`}>
          {t(`chk.state.${s}`)}</button>))}</div>
      {n && <p className="text-slate-700">{t('chk.counts', n)}</p>}{/* 已看 / 建議移除 / 合格 / 還沒看 */}
      {msg && <p className="text-slate-600">{msg}</p>}
      <table className="w-full bg-white text-xs">
        <thead><tr className="text-left"><th className="p-1">#</th><th className="p-1">{t('chk.pic')}</th><th className="p-1">{t('chk.slot')}</th>
          <th className="p-1">{t('chk.status')}</th><th className="p-1">{t('chk.reason')}</th><th className="p-1">{t('chk.cascade')}</th><th className="p-1">{t('chk.at')}</th><th className="p-1" /></tr></thead>
        <tbody>{rows.map((f, i) => (
          <tr key={f.id} className="border-t align-top"><td className="p-1">{i + 1}</td>
            <td className="p-1">{f.asset_id ? <HeadThumb id={f.asset_id} size={80} title={f.variant ?? ''} onClick={() => setBig(f)} /> : '—'}</td>
            <td className="p-1">{L(f.name) || f.figure_code}<div className="font-mono text-slate-500">{f.variant}</div></td>
            <td className="p-1">{f.status ? c(`st.${f.status}`) : '—'}</td>
            <td className="p-1">{f.reason ?? '—'}{f.why && <span className="ml-1 rounded bg-slate-200 px-1">{t(`chk.why.${f.why}`)}</span>}</td>
            <td className="p-1">{f.removed ? t('chk.cascadeN', { n: f.removed, m: f.approved }) : '—'}</td>
            <td className="p-1">{when(f.checked_at)}</td>
            <td className="p-1 space-x-1">{f.state === 'open' && state !== 'ok' && <>
              <button onClick={() => act(f, 'keep')} className="rounded border px-2">{t('chk.keep')}</button>
              {f.action === 'redraw' && <button onClick={() => act(f, 'redraw')} className="rounded bg-sky-700 px-2 text-white">{t('chk.redraw')}</button>}
              {f.action === 'delete' && <button onClick={() => act(f, 'delete')} className="rounded bg-red-700 px-2 text-white">{t('chk.delete')}</button>}</>}
              {f.state === 'kept' && <button onClick={() => act(f, 'reopen')} className="rounded border px-2">{t('chk.reopen')}</button>}</td></tr>))}{/* owner 12-03: 已保留 -> 待處理 */}
        </tbody>
      </table>
      {big?.asset_id && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setBig(null)}>{/* click outside: close */}
          <div className="flex max-h-[95vh] flex-col items-center gap-2 rounded bg-white p-3" onClick={(x) => x.stopPropagation()}>{/* click inside: stay */}
            <img src={`/api/v1/admin/assets/${big.asset_id}/file`} alt={big.variant ?? ''} className="max-h-[80vh] object-contain" />{/* full picture, same URL as the renders page */}
            <div className="flex items-center gap-2 text-sm">
              <span>{big.reason ?? '—'}</span>{/* why it is suggested */}
              {big.state === 'open' && state !== 'ok' && <>{/* buttons only while open */}
                <button onClick={() => { act(big, 'keep'); setBig(null); }} className="rounded border px-3 py-1">{t('chk.keep')}</button>
                {big.action === 'redraw' && <button onClick={() => { act(big, 'redraw'); setBig(null); }} className="rounded bg-sky-700 px-3 py-1 text-white">{t('chk.redraw')}</button>}
                {big.action === 'delete' && <button onClick={() => { act(big, 'delete'); setBig(null); }} className="rounded bg-red-700 px-3 py-1 text-white">{t('chk.delete')}</button>}</>}
              <button onClick={() => setBig(null)} className="rounded border px-3 py-1">{t('chk.close')}</button>
            </div>
          </div>
        </div>)}
    </div>
  );
}

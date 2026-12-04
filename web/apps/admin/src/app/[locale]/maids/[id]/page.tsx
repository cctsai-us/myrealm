'use client';
// One maid (owner 11-29: click her name in a maid list): name in 4 languages, ids, era / player, persona, level and stats,
// her look (each code with its name), her outfits, and every picture (large on click, approve / reject, its record).
import { useEffect, useState } from 'react';
import { useParams } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';

type L4 = Record<string, string>;
type A = { id: string; status: string; variant: string | null; width: number | null; height: number | null; model: string; prompt: string | null;
           created_at: number; review_note: string | null; origin: unknown };
type D = { id: string; kind: string; status: string; era_id: string | null; figure_id: string | null; created_at: number;
           players: { id: string; display_name: string | null; left_at: number | null }[]; look: { key: string; code: string; name: L4 | null }[];   // players (0055): everyone who has her
           outfits: Record<string, Record<string, unknown>>; assets: A[];
           data: { id?: string; name?: L4; nickname?: L4; level?: number; stats?: Record<string, number>;
                   persona?: { id: string; expression?: L4; personality?: { traits?: L4; speech?: L4 } } } };
const card = 'rounded border bg-white p-3';

export default function MaidPage() {
  const { id } = useParams<{ id: string }>();
  const t = useTranslations('maid');
  const ta = useTranslations('assets');                             // 女僕素材 (the page this one belongs to)
  const locale = useLocale(); const lang = locale.replace('-', '_').toLowerCase();
  const [d, setD] = useState<D | null>(null);
  const [msg, setMsg] = useState('');
  const [big, setBig] = useState<A | null>(null);
  const load = () => api<D>(`/maids/${id}/detail`).then(setD).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, [id]);   // eslint-disable-line react-hooks/exhaustive-deps
  const review = async (a: A, action: 'approve' | 'reject') => {
    try { await api(`/assets/${a.id}/${action}`, { method: 'POST', body: JSON.stringify({ note: null }) }); load(); }   // one click, no note
    catch (e) { setMsg((e as Error).message); }
  };
  if (!d) return <div className="text-sm">{msg || '…'}</div>;
  const n = d.data.name ?? {}; const ps = d.data.persona;

  return (
    <div className="space-y-3 text-sm">
      <Breadcrumbs extra={[{ label: ta('title'), href: '/assets' }, { label: n[lang] || n.zh_tw || d.data.id || d.id }]} />
      {msg && <div className="rounded bg-slate-100 p-2">{msg}</div>}
      <div className="flex flex-wrap items-start gap-3">
        <div className={card}>
          <h2 className="mb-1 font-bold">{t('basic')}</h2>
          <div className="text-lg font-bold">{n.zh_tw || '—'}</div>
          <div>en {n.en || '—'} · ja {n.ja || '—'} · zh_cn {n.zh_cn || '—'}</div>
          <div className="font-mono text-xs">{d.data.id} · {d.id}</div>
          <div>{t('era')}：{d.era_id ?? t('noEra')}{d.figure_id ? ` · ${t('figure')} ${d.figure_id}` : ''} · {t('status')}：{d.status}</div>
          <div>{t('player')}：{d.players.length ? d.players.map((p, i) => <span key={p.id}>{i ? '、' : ''}<a className="text-sky-700 underline" href={`/${locale}/players/${p.id}`}>{p.display_name || p.id}</a>{p.left_at ? ' ✕' : ''}</span>) : '—'}</div>
          <div>{t('level')}：{d.data.level ?? '—'} · {Object.entries(d.data.stats ?? {}).map(([k, v]) => `${t(`stat.${k}`)} ${v}`).join('、')}</div>
          <div>{t('created')}：{new Date(d.created_at).toLocaleString()}</div>
        </div>
        {ps && <div className={`${card} max-w-md`}>
          <h2 className="mb-1 font-bold">{t('persona')}（{ps.id}）</h2>
          <div>{t('expression')}：{ps.expression?.[lang] || ps.expression?.zh_tw}</div>
          <div>{t('traits')}：{ps.personality?.traits?.[lang] || ps.personality?.traits?.zh_tw}</div>
          <div>{t('speech')}：{ps.personality?.speech?.[lang] || ps.personality?.speech?.zh_tw}</div>
        </div>}
        <div className={card}>
          <h2 className="mb-1 font-bold">{t('look')}</h2>
          <table className="w-fit"><tbody>{d.look.map((x) => <tr key={x.key}><td className="pr-3 text-slate-500">{t(`lk.${x.key}`)}</td><td className="pr-3">{x.name?.[lang] || x.name?.zh_tw || x.code}</td><td className="font-mono text-xs text-slate-400">{x.code}</td></tr>)}</tbody></table>
        </div>
        <div className={`${card} max-w-md`}>
          <h2 className="mb-1 font-bold">{t('outfits')}</h2>
          {Object.entries(d.outfits).map(([k, v]) => <div key={k} className="mb-1"><b>{t(`of.${k}`)}</b>：{String((v as Record<string, unknown>).id ?? '')} {String((v as Record<string, unknown>).inner || '')}{(v as Record<string, unknown>).ref_path ? ` ${t('ref')} ${String((v as Record<string, unknown>).ref_path).split('/').pop()}` : ''}</div>)}
        </div>
      </div>
      <div className={card}>
        <h2 className="mb-2 font-bold">{t('pictures', { n: d.assets.length })}</h2>
        <div className="flex flex-wrap gap-2">{d.assets.map((a) => (   /* every picture: click = enlarge; green = activate, red = deactivate */
          <div key={a.id} className="w-32 rounded border p-1 text-xs">
            <img src={`/api/v1/admin/assets/${a.id}/thumb?size=320&crop=fit`} alt="" loading="lazy" onClick={() => setBig(a)} className="h-44 w-full cursor-zoom-in object-contain" />
            <div>{t(`st.${a.status}`)}{a.variant ? ` · ${a.variant}` : ''}</div><div className="text-slate-500">{new Date(a.created_at).toLocaleString()}</div>
            <div className="mt-1 flex gap-1">
              <button onClick={() => review(a, 'approve')} disabled={a.status === 'approved'} title={t('activate')}
                      className={`flex-1 rounded py-1 text-white ${a.status === 'approved' ? 'bg-emerald-600 ring-2 ring-emerald-300' : 'bg-emerald-500/50 hover:bg-emerald-600'}`}>{t('activate')}</button>
              <button onClick={() => review(a, 'reject')} disabled={a.status === 'rejected'} title={t('deactivate')}
                      className={`flex-1 rounded py-1 text-white ${a.status === 'rejected' ? 'bg-rose-600 ring-2 ring-rose-300' : 'bg-rose-500/50 hover:bg-rose-600'}`}>{t('deactivate')}</button>
            </div>
          </div>))}</div>
      </div>
      {big && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setBig(null)}>
          <div className="flex max-h-[92vh] gap-4 rounded bg-white p-4" onClick={(e) => e.stopPropagation()}>
            <img src={`/api/v1/admin/assets/${big.id}/file`} alt="" className="max-h-[85vh] max-w-[55vw] object-contain" />
            <div className="w-96 space-y-2 overflow-auto text-xs">
              <div>{t(`st.${big.status}`)}{big.variant ? ` · ${big.variant}` : ''} · {big.width}×{big.height} · {big.model}</div>
              {big.review_note && <div>{t('note')}：{big.review_note}</div>}
              <div className="whitespace-pre-wrap">{big.prompt}</div>
            </div>
          </div>
        </div>)}
    </div>
  );
}

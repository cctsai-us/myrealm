'use client';                                                        // runs in the browser (state, clicks)
// 商城 item editor (owner 12-03): inputs for every field; the server checks everything (POST / PUT /admin/shop/items).
import { useState } from 'react';                                    // form state
import { useTranslations } from 'next-intl';                         // labels from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import AssetPicker from '@/components/AssetPicker';                  // upload a picture or paste an asset id (kind media)
import type { Cur } from '@/lib/money';                              // shop_currencies entry

export type Item = { id: string; name: Record<string, string>; description: Record<string, string> | null; image: string | null;
  prices: Record<string, number | null> | null; price_kind: string | null; price_amount: number | null;
  gives: { kind: string; amount: number }[]; active: boolean; sort: number; note: string | null };   // controller/shop.view()
type Kind = { key: string; name: string };                           // one point kind (GET /admin/point-kinds)
const LANGS = ['zh_tw', 'zh_cn', 'ja', 'en'] as const;               // the 4 languages, input order
const empty = () => ({ zh_tw: '', zh_cn: '', ja: '', en: '' } as Record<string, string>);

export default function ShopItemForm({ item, curs, kinds, onClose, onSaved }: {   // item null = 新增
  item: Item | null; curs: Cur[]; kinds: Kind[]; onClose: () => void; onSaved: () => void }) {
  const t = useTranslations('merch');                                // labels
  const [name, setName] = useState({ ...empty(), ...(item?.name ?? {}) });           // 標題 x4
  const [desc, setDesc] = useState({ ...empty(), ...(item?.description ?? {}) });    // 說明 x4
  const [image, setImage] = useState<string | null>(item?.image ?? null);            // asset id
  const [mode, setMode] = useState<'money' | 'points'>(item?.price_kind ? 'points' : 'money');   // 付款方式
  const [money, setMoney] = useState<Record<string, string>>(Object.fromEntries(curs.map((c) => {   // "4.99" per currency
    const v = item?.prices?.[c.code]; return [c.code, v == null ? '' : (v / 10 ** c.decimals).toFixed(c.decimals)]; })));
  const [pk, setPk] = useState(item?.price_kind ?? ''); const [pa, setPa] = useState(String(item?.price_amount ?? ''));   // 點數價格
  const [gives, setGives] = useState(item?.gives.map((g) => ({ kind: g.kind, amount: String(g.amount) })) ?? []);      // 拿到
  const [active, setActive] = useState(item?.active ?? true); const [sort, setSort] = useState(String(item?.sort ?? 0));
  const [note, setNote] = useState(item?.note ?? ''); const [err, setErr] = useState('');

  const save = async () => {                                         // the body exactly as the API takes it
    const prices = Object.fromEntries(curs.map((c) => [c.code, (money[c.code] ?? '').trim() === '' ? null
      : Math.round(Number(money[c.code]) * 10 ** c.decimals)]));     // 4.99 -> 499; empty -> not sold in it
    const body = { name, description: LANGS.some((l) => desc[l].trim()) ? desc : null, image,
      prices: mode === 'money' ? prices : null, price_kind: mode === 'points' ? pk || null : null,
      price_amount: mode === 'points' ? Number(pa) || null : null, gives: gives.map((g) => ({ kind: g.kind, amount: Number(g.amount) })),
      active, sort: Number(sort) || 0, note: note.trim() || null };
    try { await api(item ? `/shop/items/${item.id}` : '/shop/items', { method: item ? 'PUT' : 'POST', body: JSON.stringify(body) });
      onSaved(); onClose(); }                                        // the page reads the list again
    catch (e) { setErr((e as Error).message); }                      // the server's reason, shown in the form
  };

  const inp = 'rounded border px-2 py-1';                            // one look for every input
  const img = image ? { id: image, status: 'approved', width: null, height: null, url: `/api/v1/admin/assets/${image}/file` } : null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40" onClick={onClose}>   {/* backdrop closes */}
      <div className="max-h-[90vh] w-fit max-w-[90vw] space-y-3 overflow-auto rounded bg-white p-4 text-sm" onClick={(e) => e.stopPropagation()}>
        <div className="grid grid-cols-[auto_16rem_24rem] items-start gap-2">{/* label | 標題 | 說明, one row per language */}
          <span /><b>{t('title')}</b><b>{t('desc')}</b>
          {LANGS.map((l) => [<span key={l} className="pt-1 text-slate-500">{t(`lang_${l}`)}</span>,
            <input key={`n${l}`} className={inp} value={name[l]} onChange={(e) => setName({ ...name, [l]: e.target.value })} />,
            <textarea key={`d${l}`} className={inp} rows={2} value={desc[l]} onChange={(e) => setDesc({ ...desc, [l]: e.target.value })} />])}
        </div>
        <div className="flex items-start gap-3"><b className="w-20">{t('image')}</b>
          <div className="w-64"><AssetPicker kind="media" value={img} onChange={(id) => setImage(id)} /></div>   {/* upload or paste */}
          {image && <button className="text-xs text-red-700 underline" onClick={() => setImage(null)}>{t('noImage')}</button>}</div>
        <div className="flex items-center gap-3"><b className="w-20">{t('pay')}</b>   {/* 真錢 / 點數 */}
          {(['money', 'points'] as const).map((x) => <label key={x}><input type="radio" checked={mode === x} onChange={() => setMode(x)} /> {t(`pay_${x}`)}</label>)}</div>
        {mode === 'money' ? <div className="flex flex-wrap gap-3 pl-20">{curs.map((c) => (   // one box per currency
          <label key={c.code}>{c.code} <input className={`${inp} w-28`} inputMode="decimal" value={money[c.code] ?? ''}
            onChange={(e) => setMoney({ ...money, [c.code]: e.target.value })} placeholder={t('notSold')} /></label>))}</div>
        : <div className="flex gap-2 pl-20"><select className={inp} value={pk} onChange={(e) => setPk(e.target.value)}>
            <option value="" />{kinds.map((k) => <option key={k.key} value={k.key}>{k.name}（{k.key}）</option>)}</select>
          <input className={`${inp} w-24`} inputMode="numeric" value={pa} onChange={(e) => setPa(e.target.value)} /></div>}
        <div className="flex items-start gap-3"><b className="w-20">{t('gives')}</b><div className="space-y-1">
          {gives.map((g, i) => <div key={i} className="flex gap-2">  {/* one row: kind + amount + 刪除 */}
            <select className={inp} value={g.kind} onChange={(e) => setGives(gives.map((x, j) => j === i ? { ...x, kind: e.target.value } : x))}>
              <option value="" />{kinds.map((k) => <option key={k.key} value={k.key}>{k.name}（{k.key}）</option>)}</select>
            <input className={`${inp} w-28`} inputMode="numeric" value={g.amount} onChange={(e) => setGives(gives.map((x, j) => j === i ? { ...x, amount: e.target.value } : x))} />
            <button className="text-xs text-red-700 underline" onClick={() => setGives(gives.filter((_, j) => j !== i))}>{t('remove')}</button></div>)}
          <button className="text-xs text-blue-700 underline" onClick={() => setGives([...gives, { kind: '', amount: '' }])}>{t('addRow')}</button></div></div>
        <div className="flex items-center gap-4 pl-20">
          <label><input type="checkbox" checked={active} onChange={(e) => setActive(e.target.checked)} /> {t('active')}</label>
          <label>{t('sort')} <input className={`${inp} w-16`} inputMode="numeric" value={sort} onChange={(e) => setSort(e.target.value)} /></label>
          <label>{t('note')} <input className={`${inp} w-56`} value={note} onChange={(e) => setNote(e.target.value)} /></label></div>
        {err && <div className="text-red-700">{err}</div>}           {/* the server's reason */}
        <div className="flex justify-end gap-2"><button className="rounded bg-slate-800 px-3 py-1 text-white" onClick={save}>{t('save')}</button>
          <button className="rounded border px-3 py-1" onClick={onClose}>{t('close')}</button></div>
      </div></div>
  );
}

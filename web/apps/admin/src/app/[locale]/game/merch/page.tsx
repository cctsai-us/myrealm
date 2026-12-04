'use client';                                                        // runs in the browser (state, clicks)
// 遊戲 › 商城 (owner 12-03): every item for sale; 新增 / 編輯 in the ShopItemForm pop-up (inputs, picture upload, 4 languages).
import { useCallback, useEffect, useState } from 'react';            // state + load on open
import { useLocale, useTranslations } from 'next-intl';              // all text from the locale files
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 遊戲 › 商城
import HeadThumb from '@/components/HeadThumb';                      // small picture by asset id
import ShopItemForm, { type Item } from '@/components/ShopItemForm'; // the form pop-up (owner 12-03)
import { money, type Cur } from '@/lib/money';                       // minor units -> shown amount (shared with 帳務)

export default function MerchPage() {
  const t = useTranslations('merch');                                // this page's labels
  const m = useTranslations('menu');                                 // breadcrumb labels
  const lang = useLocale().replace('-', '_').toLowerCase();          // zh-TW -> zh_tw (name keys)
  const [items, setItems] = useState<Item[]>([]);                    // every item
  const [curs, setCurs] = useState<Cur[]>([]);                       // currencies and decimals (setting shop_currencies)
  const [kinds, setKinds] = useState<{ key: string; name: string }[]>([]);   // point kinds for the selects
  const [edit, setEdit] = useState<{ item: Item | null } | null>(null);      // the form: item null = 新增
  const [msg, setMsg] = useState('');                                // last result / error

  const load = useCallback(() => {                                   // items + currencies + kinds, again after every save
    api<Item[]>('/shop/items').then(setItems).catch((e) => setMsg((e as Error).message));
    api<{ value: Cur[] }>('/settings/shop_currencies').then((r) => setCurs(r.value ?? [])).catch(() => setCurs([]));   // unset: amounts as stored
    api<{ key: string; name: string; active: boolean }[]>('/point-kinds')
      .then((r) => setKinds(r.filter((k) => k.active))).catch((e) => setMsg((e as Error).message));   // active kinds only
  }, []);
  useEffect(() => { load(); }, [load]);                              // once when the page opens

  const nm = (x: Record<string, string>) => x[lang] || x.zh_tw || '';   // text in the page language
  const price = (i: Item) => i.prices                                // "TWD 500 · USD 4.99", or "gem 25"
    ? Object.entries(i.prices).filter(([, v]) => v != null).map(([c, v]) => `${c} ${money(v!, curs.find((x) => x.code === c))}`).join(' · ')
    : `${i.price_kind} ${i.price_amount}`;
  return (
    <div className="space-y-4">
      <Breadcrumbs />   {/* 後台 › 遊戲 › 商城 */}
      <div className="flex items-center gap-3">
        <button className="rounded bg-slate-800 px-3 py-1 text-sm text-white" onClick={() => setEdit({ item: null })}>{t('add')}</button>   {/* 新增 */}
        {msg && <span className="text-sm text-slate-600">{msg}</span>}</div>   {/* last result */}
      <table className="w-auto rounded border bg-white text-sm">   {/* owner 12-03: as wide as its columns, not the page */}
        <thead><tr className="text-left">{['image', 'name', 'desc', 'price', 'gives', 'active', 'note'].map((k) => <th key={k} className="p-1">{t(k)}</th>)}<th /></tr></thead>
        <tbody>{items.map((i) => (
          <tr key={i.id} className={`border-t ${i.active ? '' : 'text-slate-400'}`}>   {/* hidden items greyed */}
            <td className="p-1">{i.image ? <HeadThumb id={i.image} crop="fit" size={56} /> : '—'}</td>   {/* no picture yet: — */}
            <td className="p-1">{nm(i.name)}</td>
            <td className="max-w-xs p-1 text-xs text-slate-600">{i.description ? nm(i.description) : '—'}</td>   {/* 說明 wraps */}
            <td className="p-1">{price(i)}</td>
            <td className="p-1">{i.gives.map((g) => `${g.kind} +${g.amount}`).join('、')}</td>
            <td className="p-1">{i.active ? t('on') : t('off')}</td>
            <td className="p-1 text-xs text-slate-500">{i.note}</td>
            <td className="p-1"><button className="text-blue-700 underline" onClick={() => setEdit({ item: i })}>{t('edit')}</button></td>   {/* 編輯 */}
          </tr>))}</tbody>
      </table>
      {edit && <ShopItemForm item={edit.item} curs={curs} kinds={kinds} onClose={() => setEdit(null)}
                             onSaved={() => { setMsg(t('saved')); load(); }} />}   {/* save -> read the list again */}
    </div>
  );
}

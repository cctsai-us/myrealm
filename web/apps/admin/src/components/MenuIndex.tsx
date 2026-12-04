'use client';                                                        // locale + translations in the browser
// A menu group's page (owner 12-03: every menu item has a page): its children, each a link + one line on what it is.
import Link from 'next/link';                                         // to each page
import { useLocale, useTranslations } from 'next-intl';              // labels + descriptions
import Breadcrumbs from '@/components/Breadcrumbs';                  // MyM8 › 遊戲 › 規則
import { MENU, trail } from '@/lib/menu';                            // the one menu

export default function MenuIndex({ href }: { href: string }) {      // which group, e.g. /game/rules
  const t = useTranslations('menu'); const d = useTranslations('menu_desc'); const locale = useLocale();
  const node = trail(href, MENU).at(-1);                             // the group itself
  return <div className="space-y-3"><Breadcrumbs />
    <table className="w-fit bg-white text-sm"><tbody>{(node?.children ?? []).map((c) => <tr key={c.key} className="border-t">
      <td className="p-2"><Link href={`/${locale}${c.href}`} className="text-blue-700 underline">{t(c.key)}</Link></td>
      <td className="p-2 text-slate-600">{d(c.key)}</td></tr>)}</tbody></table></div>;   // 拉霸機 | 圖案、組合、轉數、機率
}

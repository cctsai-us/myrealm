'use client';
// Breadcrumbs at the top of every admin page (owner 12-03): MyM8 › the menu path to this page (lib/menu) › extra crumbs.
import Link from 'next/link';
import { usePathname } from 'next/navigation';                       // where we are
import { useLocale, useTranslations } from 'next-intl';
import { trail } from '@/lib/menu';                                  // the one menu

export type Crumb = { label: string; href?: string };                // href is relative to /<locale>

export default function Breadcrumbs({ extra = [] }: { extra?: Crumb[] }) {   // extra: below a menu page (a player, an era …)
  const t = useTranslations('menu');                                 // brand + menu labels
  const locale = useLocale();                                        // for links
  const path = usePathname().replace(`/${locale}`, '') || '/';       // /zh-TW/slot -> /slot
  const all: Crumb[] = [{ label: t('brand'), href: '/' },            // MyM8 › 遊戲 › 規則 › 拉霸機
    ...trail(path).map((n) => ({ label: t(n.key), href: n.href })), ...extra];
  return (
    <nav aria-label="breadcrumb" className="mb-2 flex flex-wrap items-center gap-1 text-xs text-slate-500">
      {all.map((c, i) => {
        const last = i === all.length - 1;                           // current page: not a link
        return (
          <span key={i} className="flex items-center gap-1">
            {i > 0 && <span aria-hidden>›</span>}
            {c.href && !last
              ? <Link href={`/${locale}${c.href === '/' ? '' : c.href}`} className="hover:text-slate-800 hover:underline">{c.label}</Link>
              : <span className={last ? 'text-slate-800' : ''}>{c.label}</span>}
          </span>
        );
      })}
    </nav>
  );
}

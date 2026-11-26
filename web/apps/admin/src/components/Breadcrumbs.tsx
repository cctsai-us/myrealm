'use client';
// Breadcrumbs shown at the top of every admin page: 後台 › section › ... ; the last crumb is the current page.
import Link from 'next/link';
import { useLocale, useTranslations } from 'next-intl';

export type Crumb = { label: string; href?: string };                // href is relative to /<locale>

export default function Breadcrumbs({ items }: { items: Crumb[] }) {
  const t = useTranslations('menu');                                 // brand label
  const locale = useLocale();                                        // for links
  const all: Crumb[] = [{ label: t('brand'), href: '/' }, ...items];  // home first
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

import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { hasLocale, NextIntlClientProvider } from 'next-intl';
import { getMessages, getTranslations, setRequestLocale } from 'next-intl/server';
import { routing } from '@/i18n/routing';
import Header from '@/components/Header';                           // language + user, top right
import '../globals.css';

import { MENU, type Node } from '@/lib/menu';                        // the one menu (owner 12-03: shared with the breadcrumbs)

function Tree({ nodes, pre, locale, t }: { nodes: Node[]; pre: string; locale: string; t: (k: string) => string }) {
  return <>{nodes.map((n, i) => {                                    // one line per node, then its children
    const last = i === nodes.length - 1;                             // └─ for the last, ├─ for the others
    const label = <Link href={`/${locale}${n.href}`} className="rounded px-1 hover:bg-slate-100">{t(n.key)}</Link>;   // every node has a page
    return <div key={n.key}>
      <div className="flex items-center py-0.5"><span className="whitespace-pre font-mono text-slate-400">{pre}{last ? '└─ ' : '├─ '}</span>{label}</div>
      {n.children && <Tree nodes={n.children} pre={pre + (last ? '   ' : '│  ')} locale={locale} t={t} />}   {/* │ continues under ├ */}
    </div>; })}</>;
}

export function generateStaticParams() {                             // one shell per locale
  return routing.locales.map((locale) => ({ locale }));
}

export async function generateMetadata({ params }: { params: Promise<{ locale: string }> }): Promise<Metadata> {
  const { locale } = await params;
  const t = await getTranslations({ locale, namespace: 'meta' });
  return { title: t('title'), robots: { index: false, follow: false } };   // never indexed
}

export default async function AdminLayout({ children, params }: { children: React.ReactNode; params: Promise<{ locale: string }> }) {
  const { locale } = await params;
  if (!hasLocale(routing.locales, locale)) notFound();
  setRequestLocale(locale);
  const messages = await getMessages();
  const t = await getTranslations({ locale, namespace: 'menu' });
  return (
    <html lang={locale}>
      <body className="bg-slate-50 text-slate-900 antialiased">
        <NextIntlClientProvider locale={locale} messages={messages}>
          <div className="flex min-h-screen">
            <nav className="w-48 shrink-0 border-r bg-white p-3 text-sm">
              <div className="mb-4 font-bold">{t('brand')}</div>
              {MENU.map((m) => m.children
                ? <div key={m.key}>
                    <Link href={`/${locale}${m.href}`} className="block px-2 py-1.5 font-semibold text-slate-800 hover:bg-slate-100">▾ {t(m.key)}</Link>   {/* the group: its page */}
                    <div className="ml-3">                                                          {/* its pages as a file tree */}
                      <Tree nodes={m.children} pre="" locale={locale} t={t} />
                    </div>
                  </div>
                : <Link key={m.key} href={`/${locale}${m.href}`} className="block rounded px-2 py-1.5 hover:bg-slate-100">{t(m.key)}</Link>)}
            </nav>
            <div className="flex-1">
              <Header />
              <main className="p-4">{children}</main>
            </div>
          </div>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

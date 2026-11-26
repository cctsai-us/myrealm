import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { hasLocale, NextIntlClientProvider } from 'next-intl';
import { getMessages, getTranslations, setRequestLocale } from 'next-intl/server';
import { routing } from '@/i18n/routing';
import '../globals.css';

// Menu: the ready pages are built; the rest are listed (owner-approved menu) and marked "coming".
const MENU = [
  { key: 'assets', href: '/assets', ready: true },
  { key: 'maids', href: '/maids', ready: true },
  { key: 'sites', href: '/sites', ready: true },                     // 地點與史實 (era -> site -> event)
  { key: 'figures', href: '/figures', ready: true },                 // 主要人物 (spec 1-3)
  { key: 'outfits', href: null, ready: false },
  { key: 'players', href: null, ready: false },
  { key: 'mansions', href: null, ready: false },
  { key: 'pbl', href: null, ready: false },
  { key: 'words', href: null, ready: false },
  { key: 'settings', href: null, ready: false },
];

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
              {MENU.map((m) => m.ready && m.href
                ? <Link key={m.key} href={`/${locale}${m.href}`} className="block rounded px-2 py-1.5 hover:bg-slate-100">{t(m.key)}</Link>
                : <div key={m.key} className="px-2 py-1.5 text-slate-400">{t(m.key)}（{t('coming')}）</div>)}
              <div className="mt-6 space-x-2 text-xs text-slate-500">
                {routing.locales.map((l) => <Link key={l} href={`/${l}`}>{l}</Link>)}
              </div>
            </nav>
            <main className="flex-1 p-4">{children}</main>
          </div>
        </NextIntlClientProvider>
      </body>
    </html>
  );
}

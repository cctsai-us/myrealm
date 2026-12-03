import type { Metadata } from 'next';
import Link from 'next/link';
import { notFound } from 'next/navigation';
import { hasLocale, NextIntlClientProvider } from 'next-intl';
import { getMessages, getTranslations, setRequestLocale } from 'next-intl/server';
import { routing } from '@/i18n/routing';
import Header from '@/components/Header';                           // language + user, top right
import '../globals.css';

// Menu: the ready pages are built; the rest are listed (owner-approved menu) and marked "coming".
const MENU = [
  { key: 'assets', href: '/assets', ready: true },
  { key: 'eras', href: '/eras', ready: true },
  { key: 'screens', href: '/screens', ready: true },
  { key: 'slot', href: '/slot', ready: true },                       // 拉霸機: symbols, paytable, spins, odds (11-29)
  { key: 'battle', href: '/battle', ready: true },                   // 對戰: rules, rewards and odds, simulator, fights (12-01)
  { key: 'econ_sim', href: '/econ-sim', ready: true },               // 經濟模擬: wages by level against scenarios (12-01)
  { key: 'media', href: '/media', ready: true },                     // 素材庫: media pool (11-29)                 // 遊戲畫面: every game screen (11-29)                       // 時代: the only era menu (list, import, edit)
  { key: 'players', href: '/players', ready: true },                 // 玩家: list, then details (11-29)
  { key: 'renders', href: '/renders', ready: true },                 // 最近產圖: every generated picture + where it belongs (12-01)
  { key: 'my_estates', href: null, ready: true, children: [           // 我的莊園 (owner 12-02): a group, no page of its own
    { key: 'metros', href: '/estates/metros' },                      // 都市管理: metros x landmarks
  ] },
  { key: 'system', href: null, ready: true, children: [               // 系統 (owner 12-01): a group, no page of its own
    { key: 'game_settings', href: '/system/settings' },              // 遊戲設定: game.setting editor
    { key: 'status', href: '/system/status' },                       // 狀態: GPU cards, running jobs, queue
  ] },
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
              {MENU.map((m) => 'children' in m && m.children
                ? <div key={m.key}>
                    <div className="px-2 py-1.5 font-semibold text-slate-800">▾ {t(m.key)}</div>   {/* the group: 系統 */}
                    <div className="ml-4 border-l-2 border-slate-200 pl-2">                         {/* its pages, clearly under it */}
                      {m.children.map((c) => <Link key={c.key} href={`/${locale}${c.href}`} className="block rounded px-2 py-1.5 hover:bg-slate-100">{t(c.key)}</Link>)}
                    </div>
                  </div>
                : m.ready && m.href
                ? <Link key={m.key} href={`/${locale}${m.href}`} className="block rounded px-2 py-1.5 hover:bg-slate-100">{t(m.key)}</Link>
                : <div key={m.key} className="px-2 py-1.5 text-slate-400">{t(m.key)}（{t('coming')}）</div>)}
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

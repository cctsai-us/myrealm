'use client';
// Top right, as yoii's admin: language menu + the signed-in user (Cloudflare Access) with logout.
import { useEffect, useState } from 'react';
import { usePathname, useRouter } from 'next/navigation';
import { useLocale, useTranslations } from 'next-intl';
import { routing } from '@/i18n/routing';                            // the 4 locales
import { api } from '@/lib/api';                                    // same-origin admin API

const NAMES: Record<string, string> = { 'zh-TW': '繁體中文', 'zh-CN': '简体中文', en: 'English', ja: '日本語' };   // each in its own script

export default function Header() {
  const t = useTranslations('header');                               // labels
  const locale = useLocale();                                        // current language
  const path = usePathname();                                        // e.g. /zh-TW/eras
  const router = useRouter();                                        // to switch language
  const [email, setEmail] = useState('');                            // signed-in user
  const [open, setOpen] = useState<'' | 'lang' | 'user'>('');        // which menu is open

  useEffect(() => { api<{ email: string }>('/me').then((r) => setEmail(r.email)).catch(() => setEmail('')); }, []);   // once

  const go = (l: string) => {                                        // same page, other language
    setOpen('');
    router.replace(path.replace(/^\/[^/]+/, `/${l}`));               // swap only the locale segment
  };

  return (
    <header className="flex h-12 items-center justify-end gap-2 border-b bg-white px-4 text-sm">
      <div className="relative">
        <button onClick={() => setOpen(open === 'lang' ? '' : 'lang')} className="rounded px-2 py-1 hover:bg-slate-100">
          🌐 {NAMES[locale] ?? locale} ▾</button>
        {open === 'lang' && (
          <div className="absolute right-0 top-full z-50 mt-1 min-w-32 rounded border bg-white py-1 shadow">
            {routing.locales.map((l) => (
              <button key={l} onClick={() => go(l)}
                      className={`block w-full px-4 py-2 text-left hover:bg-slate-100 ${l === locale ? 'font-medium text-blue-600' : ''}`}>
                {NAMES[l] ?? l}</button>))}
          </div>)}
      </div>
      <div className="relative">
        <button onClick={() => setOpen(open === 'user' ? '' : 'user')}
                className="flex h-8 w-8 items-center justify-center rounded-full bg-blue-600 font-medium text-white">
          {(email || 'U').charAt(0).toUpperCase()}</button>
        {open === 'user' && (
          <div className="absolute right-0 top-full z-50 mt-1 min-w-48 rounded border bg-white py-1 shadow">
            <div className="border-b px-4 py-2 text-slate-600">{email || '—'}</div>
            <a href="/cdn-cgi/access/logout" className="block px-4 py-2 text-red-600 hover:bg-slate-100">{t('logout')}</a>
          </div>)}
      </div>
    </header>
  );
}

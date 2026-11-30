'use client';
// One era (era.json from GET /eras/{code}/data): its sites with event count and page status counts; a site opens its page.
import { useEffect, useState } from 'react';                         // data state
import Link from 'next/link';                                        // site links
import { useParams } from 'next/navigation';                         // [code]
import { useLocale, useTranslations } from 'next-intl';              // locale + labels
import { api } from '@/lib/api';                                     // same-origin admin API
import { loc, type Name } from '@/lib/loc';                          // 4-language names
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代 › <era>

type Era = { name: Name; year: number; sites: { id: string; name: Name; events: { pages: { status?: string }[] }[] }[] };

export default function EraPage() {
  const { code } = useParams<{ code: string }>();                    // e.g. honnoji_1582
  const t = useTranslations('eraDetail');                            // labels
  const locale = useLocale();                                        // for names and links
  const [d, setD] = useState<Era | null>(null);                      // the era.json
  const [err, setErr] = useState('');                                // API error
  useEffect(() => { api<Era>(`/eras/${code}/data`).then(setD).catch((e) => setErr(e.message)); }, [code]);   // read once
  if (!d) return <div className="p-4">{err || '…'}</div>;            // loading / error
  const count = (s: Era['sites'][0], st: string) =>                  // pages of a site in one status
    s.events.flatMap((e) => e.pages).filter((p) => (p.status ?? 'pending') === st).length;
  return (
    <div className="p-4">
      <Breadcrumbs items={[{ label: t('eras'), href: '/eras' }, { label: `${loc(d.name, locale)}（${d.year}）` }]} />
      <table className="w-fit bg-white text-sm">
        <thead><tr className="border-b text-left">
          <th className="p-2">{t('site')}</th><th className="p-2">{t('events')}</th>
          <th className="p-2">{t('st.pending')}</th><th className="p-2">{t('st.approved')}</th><th className="p-2">{t('st.rejected')}</th>
        </tr></thead>
        <tbody>{d.sites.map((s) => (
          <tr key={s.id} className="border-b">
            <td className="p-2"><Link href={`/${locale}/eras/${code}/${s.id}`} className="text-blue-700 hover:underline">{loc(s.name, locale)}</Link></td>
            <td className="p-2">{s.events.length}</td>
            <td className="p-2 text-amber-700">{count(s, 'pending')}</td>
            <td className="p-2 text-green-700">{count(s, 'approved')}</td>
            <td className="p-2 text-red-700">{count(s, 'rejected')}</td>
          </tr>))}
        </tbody>
      </table>
      {err && <div className="mt-2 text-red-700">{err}</div>}
    </div>
  );
}

'use client';
// 遊戲 › SIM › one report (owner 12-04): a screenshot in the first column (click = full size), the problem in the second,
// each issue's discussion (留言 + OK); then players and steps. ← 報告清單 goes back to the list.
import { useEffect, useState } from 'react';
import Link from 'next/link';                                         // back to the list
import { useParams, useRouter } from 'next/navigation';               // [run]; back after 刪除
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';
import Breadcrumbs from '@/components/Breadcrumbs';
import { LANG, kind, src, status, when, type Report } from '@/components/E2eReports';   // shared with the list

export default function SimReport() {
  const t = useTranslations('battle');                               // the rep_* labels live there
  const lang = LANG[useLocale()] ?? 'en';
  const { locale, run } = useParams<{ locale: string; run: string }>();   // /game/sim/<run>
  const router = useRouter();
  const [rep, setRep] = useState<Report | null>(null);               // this run's report
  const [big, setBig] = useState<string | null>(null);               // a screenshot at full size
  const [msg, setMsg] = useState('');
  const [draft, setDraft] = useState<Record<string, string>>({});   // the text box of each issue, by key
  const [mins, setMins] = useState('');                              // 分鐘數 typed (owner 12-04: old runs have none)
  const view = () => api<Report>(`/e2e/runs/${run}`).then((r) => { setRep(r); setMins(r.minutes == null ? '' : String(r.minutes)); }).catch((e) => setMsg(e.message));
  useEffect(() => { view(); }, [run]);                               // read this report once
  const del = () => {                                                // the whole run folder, after a confirm; then the list
    if (!window.confirm(t('rep_confirm_delete', { run }))) return;
    api(`/e2e/runs/${run}`, { method: 'DELETE' }).then(() => router.push(`/${locale}/game/sim`)).catch((e) => setMsg(e.message));
  };
  const shotImg = (shot: string | null) => shot
    ? <img src={src(run, shot)} alt="" className="w-80 cursor-zoom-in border" onClick={() => setBig(src(run, shot))} /> : null;
  const send = (issue: string) => {                                  // OK: save, then read the report again
    const text = (draft[issue] ?? '').trim();
    if (!text) return;                                               // nothing typed
    api(`/e2e/runs/${run}/replies`, { method: 'POST', body: JSON.stringify({ issue, who: 'owner', text }) })
      .then(() => { setDraft({ ...draft, [issue]: '' }); view(); }).catch((e) => setMsg(e.message));
  };
  const saveMins = () => api(`/e2e/runs/${run}/minutes`, { method: 'PUT', body: JSON.stringify({ minutes: Number(mins) }) })
    .then(() => { setMsg(t('saved')); view(); }).catch((e) => setMsg(e.message));   // a bad value: the server's 400 message
  const at = (ms: number) => new Date(ms).toLocaleString();          // reply time
  const line = (k: string, v: string | number) => (v === '' ? null : <div><b>{t(k)}</b>：{v}</div>);

  return <div className="space-y-3">
    <Breadcrumbs />
    <Link href={`/${locale}/game/sim`} className="text-blue-700 underline">{t('rep_back')}</Link>   {/* ← 報告清單 */}
    {msg && <div className="text-sm text-red-600">{msg}</div>}
    {rep && <section className="space-y-3">
      <div className="flex items-center gap-3">
        <h3 className="font-semibold">#{rep.id} · {when(rep.run)} · {kind(t, rep)} · {rep.ok ? t('rep_ok') : t('rep_bad')} · {status(t, rep.reviewed)}</h3>
        <button className="rounded border bg-white px-2 py-0.5 text-red-600" onClick={del}>{t('rep_delete')}</button></div>
      {rep.flow === 'sim' && <div className="flex items-center gap-2 text-sm">{/* owner 12-04: type how long it ran */}
        <label htmlFor="rep-minutes">{t('rep_minutes')}</label>
        <input id="rep-minutes" type="number" min={1} max={1440} className="w-24 rounded border px-2 py-1" value={mins} onChange={(e) => setMins(e.target.value)} />
        <button className="rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40" disabled={!(Number(mins) > 0)} onClick={saveMins}>{t('save')}</button></div>}
      <table className="w-fit bg-white text-sm"><tbody>
        {rep.issues.length === 0 && <tr><td className="p-2">{t('rep_no_issues')}</td></tr>}
        {rep.issues.map((i, n) => <tr key={n} className="border-t align-top">
          <td className="w-[21rem] p-2">{shotImg(i.shot)}</td>
          <td className="max-w-2xl space-y-1 p-2">{line('rep_problem', i.kind)}{line('rep_detail', i.detail)}{line('rep_count', i.count)}
            {line('rep_players', i.players.join('、'))}{line('rep_category', t(`rep_cat_${i.category || 'none'}`))}
            {i.severity && line('rep_severity', t(`rep_sev_${i.severity}`))}
            {line('rep_reason', i.reason[lang] ?? '')}{line('rep_suggestion', i.suggestion[lang] ?? '')}
            <div className="mt-2 rounded border bg-slate-50 p-2">{/* owner 12-03: discuss each issue here */}
              <div className="font-semibold">{t('rep_discuss')}</div>
              {i.replies.map((x, k) => <div key={k} className="whitespace-pre-wrap">{/* the thread, oldest first */}
                <b className={x.who === 'owner' ? 'text-blue-700' : 'text-purple-700'}>{t(x.who === 'owner' ? 'rep_who_owner' : 'rep_who_claude')}</b>
                <span className="text-slate-500"> {at(x.at)}</span>：{x.text}</div>)}
              <div className="mt-1 flex gap-2">
                <textarea className="flex-1 rounded border p-1" rows={2} placeholder={t('rep_reply_ph')}
                  value={draft[i.key] ?? ''} onChange={(e) => setDraft({ ...draft, [i.key]: e.target.value })} />
                <button className="self-end rounded bg-slate-800 px-3 py-1 text-white disabled:opacity-40" disabled={!(draft[i.key] ?? '').trim()}
                  onClick={() => send(i.key)}>{t('rep_ok_btn')}</button></div>
            </div></td></tr>)}</tbody></table>

      {rep.players.length > 0 && <table className="bg-white text-sm"><thead className="text-left text-slate-500"><tr>
        {['rep_player', 'rep_actions', 'rep_errors', 'rep_balances'].map((h) => <th key={h} className="p-2">{t(h)}</th>)}</tr></thead>
        <tbody>{rep.players.map((p) => <tr key={p.name} className="border-t"><td className="p-2">{p.name}</td><td className="p-2">{p.actions}</td>
          <td className="p-2">{p.errors}</td><td className="p-2">{Object.entries(p.balances).map(([k, v]) => `${k} ${v.toLocaleString()}`).join(' · ')}</td></tr>)}</tbody></table>}

      {rep.steps.length > 0 && <table className="w-fit bg-white text-sm"><tbody>
        {[...rep.steps].sort((a, b) => Number(a.ok) - Number(b.ok)).map((s, n) => <tr key={n} className="border-t align-top">
          <td className="w-[21rem] p-2">{s.ok ? null : shotImg(s.shot)}</td>
          <td className="max-w-2xl p-2"><b className={s.ok ? 'text-green-700' : 'text-red-600'}>{s.ok ? 'PASS' : 'FAIL'}</b> {s.step}
            <div>{s.detail}</div><div className="text-slate-500">{s.at_s} s</div></td></tr>)}</tbody></table>}
    </section>}

    {big && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setBig(null)}>
      <img src={big} alt="" className="max-h-[95vh] max-w-[95vw]" /></div>}
  </div>;
}

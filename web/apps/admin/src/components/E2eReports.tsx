'use client';
// Owner 12-03: 對戰 › 測試 › 測試報告: every e2e / sim run with 檢視 and 刪除; 檢視 shows the report below:
// a screenshot in the first column (click = full size), what the problem is in the second; then players and steps.
import { useEffect, useState } from 'react';
import { useLocale, useTranslations } from 'next-intl';
import { api } from '@/lib/api';

type L4 = Record<string, string>;                                    // {en, ja, zh_tw, zh_cn}
type Reply = { issue: string; who: 'owner' | 'claude'; at: number; text: string };   // owner 12-03: the discussion
type RunRow = { id: string; reviewed: boolean; run: string; flow: string; has_report: boolean; ok: boolean | null; issues: number | null;
  errors: number | null; players: number | null; minutes: number | null };
type Issue = { key: string; replies: Reply[]; id: string; kind: string; detail: string; count: number; players: string[]; shot: string | null;
  category: string; severity: string; reason: L4; suggestion: L4 };
type Step = { step: string; ok: boolean; detail: string; at_s: number; shot: string | null };
type Player = { name: string; actions: number; errors: number; balances: Record<string, number> };
type Report = { id: string; reviewed: boolean; run: string; flow: string; ok: boolean; minutes: number | null; issues: Issue[]; errors: number; players: Player[]; steps: Step[] };

const LANG: Record<string, string> = { 'zh-TW': 'zh_tw', 'zh-CN': 'zh_cn', ja: 'ja', en: 'en' };   // site locale -> data key

export default function E2eReports() {
  const t = useTranslations('battle');
  const lang = LANG[useLocale()] ?? 'en';
  const [runs, setRuns] = useState<RunRow[]>([]);
  const [rep, setRep] = useState<Report | null>(null);               // the run being viewed
  const [big, setBig] = useState<string | null>(null);               // a screenshot at full size
  const [msg, setMsg] = useState('');
  const [draft, setDraft] = useState<Record<string, string>>({});   // the text box of each issue, by key
  const load = () => api<RunRow[]>('/e2e/runs').then(setRuns).catch((e) => setMsg(e.message));
  useEffect(() => { load(); }, []);
  const view = (run: string) => api<Report>(`/e2e/runs/${run}`).then(setRep).catch((e) => setMsg(e.message));
  const del = (run: string) => {                                     // the whole run folder, after a confirm
    if (!window.confirm(t('rep_confirm_delete', { run }))) return;
    api(`/e2e/runs/${run}`, { method: 'DELETE' }).then(() => { if (rep?.run === run) setRep(null); load(); }).catch((e) => setMsg(e.message));
  };
  const src = (run: string, shot: string) => `/api/v1/admin/e2e/runs/${run}/shots/${shot.split('/').map(encodeURIComponent).join('/')}`;   // same origin, Access header added by Cloudflare
  const when = (run: string) => `${run.slice(4, 6)}-${run.slice(6, 8)} ${run.slice(9, 11)}:${run.slice(11, 13)}`;   // 20261203-114604 -> 12-03 11:46
  const kind = (r: RunRow | Report) => (r.flow === 'sim' ? t('rep_sim', { n: (Array.isArray(r.players) ? r.players.length : r.players) ?? 0, m: r.minutes ?? '?' }) : r.flow);
  const shotImg = (run: string, shot: string | null) => shot
    ? <img src={src(run, shot)} alt="" className="w-80 cursor-zoom-in border" onClick={() => setBig(src(run, shot))} /> : null;
  const send = (run: string, issue: string) => {                     // OK: save, then read the report and list again
    const text = (draft[issue] ?? '').trim();
    if (!text) return;                                               // nothing typed
    api(`/e2e/runs/${run}/replies`, { method: 'POST', body: JSON.stringify({ issue, who: 'owner', text }) })
      .then(() => { setDraft({ ...draft, [issue]: '' }); view(run); load(); }).catch((e) => setMsg(e.message));
  };
  const at = (ms: number) => new Date(ms).toLocaleString();          // reply time
  const status = (reviewed: boolean) => t(reviewed ? 'rep_reviewed' : 'rep_unreviewed');   // 已審閱 / 未審閱
  const line = (k: string, v: string | number) => (v === '' ? null : <div><b>{t(k)}</b>：{v}</div>);

  return <div className="space-y-3">
    {msg && <div className="text-sm text-red-600">{msg}</div>}
    <table className="bg-white text-sm"><thead className="text-left text-slate-500"><tr>
      {['rep_id', 'rep_time', 'rep_kind', 'rep_result', 'rep_issues', 'rep_status', ''].map((h, i) => <th key={i} className="p-2">{h && t(h)}</th>)}</tr></thead>
      <tbody>{runs.map((r) => <tr key={r.run} className={`border-t ${rep?.run === r.run ? 'bg-amber-50' : ''}`}>
        <td className="p-2 font-mono">{r.id}</td><td className="p-2">{when(r.run)}</td><td className="p-2">{kind(r)}</td>
        <td className={`p-2 ${r.ok ? 'text-green-700' : 'text-red-600'}`}>{!r.has_report ? t('rep_none') : r.ok ? t('rep_ok') : t('rep_bad')}</td>
        <td className="p-2">{r.has_report ? t('rep_issue_n', { k: r.issues ?? 0, n: r.errors ?? 0 }) : '—'}</td>
        <td className={`p-2 ${r.reviewed ? 'text-green-700' : 'text-slate-500'}`}>{status(r.reviewed)}</td>
        <td className="space-x-2 p-2">
          <button className="rounded border bg-white px-2 py-0.5" disabled={!r.has_report} onClick={() => view(r.run)}>{t('rep_view')}</button>
          <button className="rounded border bg-white px-2 py-0.5 text-red-600" onClick={() => del(r.run)}>{t('rep_delete')}</button></td></tr>)}</tbody></table>

    {rep && <section className="space-y-3">
      <h3 className="font-semibold">#{rep.id} · {when(rep.run)} · {kind(rep)} · {rep.ok ? t('rep_ok') : t('rep_bad')} · {status(rep.reviewed)}</h3>
      <table className="w-fit bg-white text-sm"><tbody>
        {rep.issues.length === 0 && <tr><td className="p-2">{t('rep_no_issues')}</td></tr>}
        {rep.issues.map((i, n) => <tr key={n} className="border-t align-top">
          <td className="w-[21rem] p-2">{shotImg(rep.run, i.shot)}</td>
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
                  onClick={() => send(rep.run, i.key)}>{t('rep_ok_btn')}</button></div>
            </div></td></tr>)}</tbody></table>

      {rep.players.length > 0 && <table className="bg-white text-sm"><thead className="text-left text-slate-500"><tr>
        {['rep_player', 'rep_actions', 'rep_errors', 'rep_balances'].map((h) => <th key={h} className="p-2">{t(h)}</th>)}</tr></thead>
        <tbody>{rep.players.map((p) => <tr key={p.name} className="border-t"><td className="p-2">{p.name}</td><td className="p-2">{p.actions}</td>
          <td className="p-2">{p.errors}</td><td className="p-2">{Object.entries(p.balances).map(([k, v]) => `${k} ${v.toLocaleString()}`).join(' · ')}</td></tr>)}</tbody></table>}

      {rep.steps.length > 0 && <table className="w-fit bg-white text-sm"><tbody>
        {[...rep.steps].sort((a, b) => Number(a.ok) - Number(b.ok)).map((s, n) => <tr key={n} className="border-t align-top">
          <td className="w-[21rem] p-2">{s.ok ? null : shotImg(rep.run, s.shot)}</td>
          <td className="max-w-2xl p-2"><b className={s.ok ? 'text-green-700' : 'text-red-600'}>{s.ok ? 'PASS' : 'FAIL'}</b> {s.step}
            <div>{s.detail}</div><div className="text-slate-500">{s.at_s} s</div></td></tr>)}</tbody></table>}
    </section>}

    {big && <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/70" onClick={() => setBig(null)}>
      <img src={big} alt="" className="max-h-[95vh] max-w-[95vw]" /></div>}
  </div>;
}

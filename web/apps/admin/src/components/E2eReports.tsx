// Owner 12-04: the e2e / sim report pieces shared by 遊戲 › SIM (the list, app/[locale]/game/sim/page.tsx) and one
// report (app/[locale]/game/sim/[run]/page.tsx): types, labels, the screenshot URL. No component here.
type T = (key: string, values?: Record<string, string | number>) => string;   // next-intl's t('battle')

export type L4 = Record<string, string>;                             // {en, ja, zh_tw, zh_cn}
export type Reply = { issue: string; who: 'owner' | 'claude'; at: number; text: string };   // owner 12-03: the discussion
export type RunRow = { id: string; reviewed: boolean; run: string; flow: string; has_report: boolean; ok: boolean | null; issues: number | null;
  errors: number | null; players: number | null; minutes: number | null };
export type Issue = { key: string; replies: Reply[]; id: string; kind: string; detail: string; count: number; players: string[]; shot: string | null;
  category: string; severity: string; reason: L4; suggestion: L4 };
export type Step = { step: string; ok: boolean; detail: string; at_s: number; shot: string | null };
export type Player = { name: string; actions: number; errors: number; balances: Record<string, number> };
export type Report = { id: string; reviewed: boolean; run: string; flow: string; ok: boolean; minutes: number | null; issues: Issue[]; errors: number; players: Player[]; steps: Step[] };

export const LANG: Record<string, string> = { 'zh-TW': 'zh_tw', 'zh-CN': 'zh_cn', ja: 'ja', en: 'en' };   // site locale -> data key

export const src = (run: string, shot: string) => `/api/v1/admin/e2e/runs/${run}/shots/${shot.split('/').map(encodeURIComponent).join('/')}`;   // same origin, Access header added by Cloudflare
export const when = (run: string) => `${run.slice(4, 6)}-${run.slice(6, 8)} ${run.slice(9, 11)}:${run.slice(11, 13)}`;   // 20261203-114604 -> 12-03 11:46
export const kind = (t: T, r: RunRow | Report) => (r.flow === 'sim'
  ? t('rep_sim', { n: (Array.isArray(r.players) ? r.players.length : r.players) ?? 0, m: r.minutes ?? '?' }) : r.flow);   // sim: players x minutes
export const status = (t: T, reviewed: boolean) => t(reviewed ? 'rep_reviewed' : 'rep_unreviewed');   // 已審閱 / 未審閱

// Shared by the maid screens (owner 12-05, was in MaidCard.tsx): one row of GET /api/v1/player/maids, the stat names,
// and small text helpers (one language of a 4-language text, h:m:s, "{n}" fill-in).
import { lang } from './i18n';

export type T4 = Record<string, string | null | undefined>;           // {zh_tw, zh_cn, ja, en}
export type St = { value: number | null; max: number; level?: number };
export type Klass = { fee: number | null; hours: number | null; left: number };   // her next class of one stat (training_rules formulas)
export type MyMaid = { id: string; kind: string; name: T4; level: number; wage: number; image: string | null; unpaid_days: number;
                       training: { to: number; until: number; stat: string | null } | null; busy: boolean; stats: Record<string, St>;
                       classes: Record<string, Klass> | null; intro: T4; debt: number };   // debt: coins owed to her (owner 12-05)   // intro: her persona line (owner 12-05)
export const STATS = ['stamina', 'strength', 'intelligence', 'endurance'] as const;   // the table's order (owner 12-05)
export const TRAINABLE = ['strength', 'intelligence', 'endurance'] as const;          // a class is for one of these
export const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || '' : '');           // one language of a 4-language text
export const hms = (ms: number) => { const s = Math.max(0, Math.floor(ms / 1000)); const p = (n: number) => String(n).padStart(2, '0');
  return `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}`; };
export const fill = (s: string, v: Record<string, string | number>) => Object.entries(v).reduce((a, [k, x]) => a.split(`{${k}}`).join(String(x)), s);   // "{n}" -> 3

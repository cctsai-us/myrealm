// Owner 12-05: the 費用 rules are by era (templates/era/rules.json -> each era's era.json "rules"). One read and one
// write for every editor on the page: GET /admin/eras/{era}/rules, PUT /admin/eras/{era}/rules/{key}.
import { api } from '@/lib/api';                                     // same-origin admin API

export type EraRule<T> = { value: T | null; shared: boolean };       // shared = not set for this era: the shared setting shown

export const getRule = <T,>(era: string, key: string) =>             // one rule of one era (+ whether it is the shared one)
  api<Record<string, EraRule<T>>>(`/eras/${era}/rules`).then((r) => r[key] ?? { value: null, shared: true });

export const putRule = (era: string, key: string, value: unknown) => // into that era's era.json (the server checks it as the setting PUT does)
  api(`/eras/${era}/rules/${key}`, { method: 'PUT', body: JSON.stringify({ value }) });

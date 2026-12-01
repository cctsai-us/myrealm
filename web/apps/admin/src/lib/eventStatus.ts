// Owner 12-01: an Event is ready for review when each of its 3 scenes has what it needs — a picture; figures on
// scenes 1-2; the Event's rift on scene 3; the Event's letter. Shared by the site page (3 x 4 grid) and the era page (counts).
export type EvPage = { status?: string; figure_ids?: string[]; scene?: { asset_id?: string } };   // one scene page
export type EvLike = { id: string; status?: string; letter?: { zh_tw?: unknown } | null; pages: EvPage[] };   // one Event
export const COLS = ['pic', 'fig', 'rift', 'letter'] as const;       // the 4 contents (columns of the grid)
export type Col = (typeof COLS)[number];

export const riftEvents = (list?: { event_id?: string | null }[]) => new Set((list ?? []).map((r) => r.event_id));   // events that have their rift

export function cell(e: EvLike, p: EvPage, i: number, c: Col, rifts: Set<string | null | undefined>): boolean | null {   // done / missing / not needed
  if (c === 'pic') return !!p.scene?.asset_id;                       // its scene picture
  if (c === 'fig') return i < 2 ? !!p.figure_ids?.length : null;     // scenes 1-2: at least one figure (scene 3 shows the rift)
  if (c === 'rift') return i === 2 ? rifts.has(e.id) : null;         // scene 3: the Event's rift
  return !!e.letter?.zh_tw;                                          // the Event's letter (every scene)
}

export const ready = (e: EvLike, rifts: Set<string | null | undefined>) =>   // every cell green (or not needed)
  e.pages.length === 3 && e.pages.every((p, i) => COLS.every((c) => cell(e, p, i, c, rifts) !== false));

export const evStatus = (e: EvLike, rifts: Set<string | null | undefined>) =>   // draft / review / published / unpublished
  e.status === 'published' || e.status === 'unpublished' ? e.status : ready(e, rifts) ? 'review' : 'draft';

export const EV_STATUSES = ['draft', 'review', 'published', 'unpublished'] as const;   // order of the era page columns

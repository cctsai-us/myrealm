'use client';                                                        // state in the browser
// Sortable tables (owner 12-03): click a header = sort by it, again = reverse; returns row INDEXES so edits hit the right row.
// Owner 12-04: the pieces are exported too (state, sorter, header cell), for pages that build their rows after an early return.
import { useState } from 'react';                                    // the clicked column

export type SortKey = { k: string; up: boolean } | null;             // the clicked column and its direction; null = as stored
type Val = string | number;                                          // what a column sorts by

export function useSortKey() { return useState<SortKey>(null); }    // the state alone (call before any early return)

export function sortOrder<T>(rows: T[], val: (r: T, k: string) => Val, s: SortKey): number[] {   // row indexes in the clicked order
  const order = rows.map((_, i) => i);                               // indexes into rows
  if (s) order.sort((a, b) => { const x = val(rows[a], s.k), y = val(rows[b], s.k);
    const r = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return s.up ? r : -r; });                                        // ▲ small first, ▼ big first
  return order;
}

export function sortTh(s: SortKey, setS: (v: SortKey) => void, k: string, label: React.ReactNode) {   // a clickable header cell
  return <th key={k} className="cursor-pointer select-none p-2"
    onClick={() => setS(s?.k === k ? { k, up: !s.up } : { k, up: false })}>{label}{s?.k === k ? (s.up ? ' ▲' : ' ▼') : ''}</th>;
}

export function useSort<T>(rows: T[], val: (r: T, k: string) => Val) {
  const [s, setS] = useSortKey();
  return { order: sortOrder(rows, val, s), th: (k: string, label: string) => sortTh(s, setS, k, label) };   // order: indexes to show; th: header cell
}

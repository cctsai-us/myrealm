'use client';                                                        // state in the browser
// Sortable tables (owner 12-03): click a header = sort by it, again = reverse; returns row INDEXES so edits hit the right row.
import { useState } from 'react';                                    // the clicked column

export function useSort<T>(rows: T[], val: (r: T, k: string) => string | number) {   // val: what a column sorts by
  const [s, setS] = useState<{ k: string; up: boolean } | null>(null);   // null = as stored
  const order = rows.map((_, i) => i);                               // indexes into rows
  if (s) order.sort((a, b) => { const x = val(rows[a], s.k), y = val(rows[b], s.k);
    const r = typeof x === 'number' && typeof y === 'number' ? x - y : String(x).localeCompare(String(y));
    return s.up ? r : -r; });                                        // ▲ small first, ▼ big first
  const th = (k: string, label: string) => <th key={k} className="cursor-pointer select-none p-2"   // a clickable header
    onClick={() => setS(s?.k === k ? { k, up: !s.up } : { k, up: false })}>{label}{s?.k === k ? (s.up ? ' ▲' : ' ▼') : ''}</th>;
  return { order, th };                                              // order: indexes to show; th: header cell
}

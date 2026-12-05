// The envelope's inbox (owner 12-04): the subjects of the player's letters (event letters for now), newest first; unread
// = bold. Owner 12-05: the pop-up is always the size of letter_rules.inbox_rows rows (fewer letters: same size), with
// << >> pages at the bottom. Tap a row: that letter (its first open stores the click ts). Look: later.
// Data: GET /api/v1/player/letters?page=N; a letter: POST /api/v1/player/letters/{id}/open (in Letter).
import { useEffect, useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import { playerApi, publicApi } from './api';
import { lang } from './i18n';
import Letter from './Letter';
import { dimStyle, useDim } from './overlay';                                   // owner 12-05: the same darkening for every pop-up

type Row = { id: string; kind: string; subject: Record<string, string | null | undefined>; unread: boolean; sent_at: number };
type Box = { letters: Row[]; page: number; pages: number; rows: number };
const tx = (x: Row['subject']) => x[lang()] || x.zh_tw || '';          // one language of a 4-language text
const ROW = 48;                                                       // one row's height (px; no UI yet, owner 12-04)

export default function Inbox({ onClose }: { onClose: () => void }) {
  const [box, setBox] = useState<Box | null>(null);                   // null = loading
  const dim = useDim();                                               // overlay_rules.dim
  const [page, setPage] = useState(0);                                // 0 = the newest letters
  const [err, setErr] = useState('');
  const [open, setOpen] = useState<string | null>(null);              // the letter being read
  const [texts, setTexts] = useState<Record<string, string>>({});     // << >> (the letter screen's texts prev / next)
  const load = () => playerApi<Box>(`/api/v1/player/letters?page=${page}`).then(setBox).catch((e) => setErr((e as Error).message));
  useEffect(() => { load(); }, [page]);
  useEffect(() => { publicApi<{ texts: Record<string, string> }>(`/api/v1/screens/letter?lang=${lang()}`).then((x) => setTexts(x.texts)).catch(() => {}); }, []);
  if (open) return <Letter start="letter" id={open} onClose={() => { setOpen(null); load(); }} />;   // back: read rows no longer bold
  const n = box?.rows ?? 0;                                           // the pop-up's row count, letters or not
  const arrow = (label: string | undefined, to: number, on: boolean) =>   // a page button; greyed when there is no page that way
    <Pressable disabled={!on} onPress={() => setPage(to)} style={{ paddingHorizontal: 18, paddingVertical: 8 }}>
      <Text style={{ fontSize: 20, fontWeight: '800', color: on ? '#3a2a1a' : '#c8bca4' }}>{label ?? ''}</Text></Pressable>;
  return <Pressable onPress={onClose} style={{ ...dimStyle(dim), zIndex: 400, alignItems: 'center', justifyContent: 'center' }}>   {/* tap outside: close */}
    <Pressable onPress={() => {}} style={{ width: '86%', backgroundColor: '#fffaf0', borderRadius: 10, paddingTop: 6 }}>   {/* plain list (owner 12-04: no UI yet) */}
      <View style={{ height: n * ROW }}>                              {/* always n rows tall (owner 12-05) */}
        {err ? <Text style={{ padding: 14, color: '#a00' }}>{err}</Text> : null}
        {(box?.letters ?? []).map((r) => <Pressable key={r.id} onPress={() => setOpen(r.id)} style={{ height: ROW, justifyContent: 'center', paddingHorizontal: 14, borderBottomWidth: 1, borderBottomColor: '#e8dcc0' }}>
          <Text numberOfLines={1} style={{ fontSize: 16, color: '#3a2a1a', fontWeight: r.unread ? '800' : '400' }}>{tx(r.subject)}</Text></Pressable>)}   {/* unread = bold */}
      </View>
      <View style={{ flexDirection: 'row', justifyContent: 'space-between', alignItems: 'center', borderTopWidth: 1, borderTopColor: '#e8dcc0' }}>   {/* << page >> */}
        {arrow(texts.prev, (box?.page ?? 0) - 1, !!box && box.page > 0)}
        <Text style={{ fontSize: 14, color: '#7a6a50' }}>{box ? `${box.page + 1}/${box.pages}` : ''}</Text>
        {arrow(texts.next, (box?.page ?? 0) + 1, !!box && box.page < box.pages - 1)}
      </View>
    </Pressable>
  </Pressable>;
}

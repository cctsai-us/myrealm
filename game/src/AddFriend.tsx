// ＋好友 (owner 12-02): one small button wherever another player shows up (raid result, alerts). Hidden for
// my friends; 已邀請 once asked; if they had asked me, tapping makes us friends. State: GET /api/v1/player/friends,
// loaded once and shared by every button. Texts: the "friends" screen (admin, 4 languages).
import { useEffect, useState } from 'react';
import { Pressable, Text } from 'react-native';
import { playerApi, publicApi } from './api';
import { lang } from './i18n';
import type { Screen } from './ScreenView';
import { listen } from './live';                                    // 即時推播 (owner 12-02)

export type FriendsPage = { code: string; max: number | null; outgoing: string[];
  incoming: { id: string; player: string; name: string; at: number }[];
  friends: { id: string; player: string; name: string; last_seen_at: number | null }[] };   // owner 12-02: nothing about raids
let page: Promise<FriendsPage> | null = null;                          // one load for every button on screen
let texts: Promise<Record<string, string>> | null = null;              // the "friends" screen texts
export const friendsPage = (fresh = false) => (fresh || !page ? (page = playerApi<FriendsPage>('/api/v1/player/friends')) : page);   // fresh: after a change
export const friendsTexts = () => texts ?? (texts = publicApi<Screen>(`/api/v1/screens/friends?lang=${lang()}`).then((s) => s.texts));

export default function AddFriend({ id, size = 12 }: { id?: string | null; size?: number }) {   // id: the other player's id
  const [st, setSt] = useState<'none' | 'asked' | 'friend' | null>(null);   // null: not known yet (nothing drawn)
  const [t, setT] = useState<Record<string, string>>({});
  const [err, setErr] = useState('');
  useEffect(() => {
    if (!id) return;
    friendsTexts().then(setT).catch(() => {});
    const check = (fresh = false) => friendsPage(fresh).then((x) => setSt(x.friends.some((f) => f.player === id) ? 'friend' : x.outgoing.includes(id) ? 'asked' : 'none')).catch(() => {});
    check();
    return listen('friends', () => check(true));                       // they accepted / removed: the button follows
  }, [id]);
  if (!id || !st || st === 'friend') return null;                     // friends: no button
  const ask = () => playerApi<{ status: string }>('/api/v1/player/friends', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ player: id }) })
    .then((r) => { setSt(r.status === 'accepted' ? 'friend' : 'asked'); friendsPage(true); })   // they had asked me: friends now
    .catch((e) => setErr(t[`err_${((e as { code?: string }).code ?? '').replace('.', '_')}`] || (e as Error).message));   // 好友已滿 ...
  return <Pressable disabled={st === 'asked'} onPress={ask} hitSlop={6}
    style={{ alignSelf: 'flex-start', paddingHorizontal: 8, paddingVertical: 2, borderRadius: 999, borderWidth: 1.2, borderColor: '#ffd36a', backgroundColor: st === 'asked' ? 'rgba(0,0,0,0.45)' : '#2e6b3f' }}>
    <Text numberOfLines={1} style={{ color: '#fff3d6', fontSize: size, fontWeight: '800' }}>{err || (st === 'asked' ? t.asked : t.add)}</Text></Pressable>;
}

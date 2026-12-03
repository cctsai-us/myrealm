// 好友 (owner 12-02, from the ☰ menu): asks waiting for me (接受 / 拒絕), my friends (name, last seen, 金庫可不可以搜 —
// yes/no only, never coins — 刪除 with a second tap), my 好友碼 + 複製, and a box to type someone's code.
// Data: GET /api/v1/player/friends. Texts: the "friends" screen (admin, 4 languages). Never LINE friends.
import { useEffect, useState } from 'react';
import { Pressable, ScrollView, Text, TextInput, View } from 'react-native';
import { useFonts } from 'expo-font';
import { playerApi } from '../src/api';
import { FriendsPage, friendsPage, friendsTexts } from '../src/AddFriend';
import { useTopBarHeight } from '../src/TopBar';
import { fill } from '../src/MaidCard';
import { listen } from '../src/live';                              // 即時推播 (owner 12-02)

const ago = (t: Record<string, string>, at: number | null) => {       // 剛剛 / n 分鐘前 / n 小時前 / n 天前
  if (!at) return '';
  const m = Math.floor((Date.now() - at) / 60000);
  return m < 1 ? t.just_now : m < 60 ? fill(t.min_ago, { n: m }) : m < 1440 ? fill(t.hour_ago, { n: Math.floor(m / 60) }) : fill(t.day_ago, { n: Math.floor(m / 1440) });
};

export default function Page() {
  useFonts({ AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf') });
  const barH = useTopBarHeight();                                    // under the shared top bar
  const [t, setT] = useState<Record<string, string> | null>(null);
  const [d, setD] = useState<FriendsPage | null>(null);
  const [code, setCode] = useState('');                              // the code typed in
  const [msg, setMsg] = useState('');
  const [sure, setSure] = useState<string | null>(null);             // 刪除: the row waiting for its second tap
  const load = () => friendsPage(true).then(setD).catch((e) => setMsg((e as Error).message));
  useEffect(() => { friendsTexts().then(setT).catch(() => {}); load(); return listen('friends', load); }, []);   // someone asked / accepted / removed
  if (!t) return <View style={{ flex: 1, backgroundColor: '#1b1410' }} />;
  const err = (e: unknown) => setMsg(t[`err_${((e as { code?: string }).code ?? '').replace('.', '_')}`] || (e as Error).message);   // 找不到這個好友碼 ...
  const post = (path: string, body?: object, method = 'POST') => playerApi<{ status: string }>(`/api/v1/player/friends${path}`,
    { method, headers: { 'Content-Type': 'application/json' }, body: body ? JSON.stringify(body) : undefined });
  const send = () => code.trim() && post('', { code: code.trim() }).then((r) => { setMsg(r.status === 'accepted' ? t.now_friends : t.sent); setCode(''); load(); }).catch(err);
  const copy = () => (globalThis.navigator?.clipboard?.writeText(d?.code ?? '') ?? Promise.reject()).then(() => setMsg(t.copied)).catch(() => setMsg(d?.code ?? ''));   // no clipboard: show it to copy by hand
  const btn = (label: string, onPress: () => void, gold = true) => <Pressable onPress={onPress} hitSlop={4}
    style={{ paddingHorizontal: 12, paddingVertical: 6, borderRadius: 8, borderWidth: 1.5, borderColor: '#ffd36a', backgroundColor: gold ? '#c9932b' : 'rgba(0,0,0,0.4)' }}>
    <Text style={{ color: gold ? '#2a1205' : '#fff3d6', fontSize: 14, fontWeight: '800' }}>{label}</Text></Pressable>;
  const box = { borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.9)', padding: 10, gap: 8 } as const;
  const head = (s: string) => <Text style={{ color: '#ffe9a8', fontSize: 16, fontWeight: '800' }}>{s}</Text>;
  const n = d?.friends.length ?? 0;

  return <View style={{ flex: 1, backgroundColor: '#1b1410' }}>
    <ScrollView contentContainerStyle={{ paddingTop: barH + 8, paddingHorizontal: 10, paddingBottom: 30, gap: 10 }}>
      <Text style={{ color: '#f6e7b8', fontSize: 22, fontFamily: 'AoyagiReishoTitle', paddingHorizontal: 4 }}>{t.title}</Text>
      {!!d?.incoming.length && <View style={box}>{head(t.incoming)}   {/* asks waiting for me */}
        {d.incoming.map((x) => <View key={x.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text numberOfLines={1} style={{ flex: 1, color: '#fff3d6', fontSize: 15, fontWeight: '700' }}>{x.name}</Text>
          {btn(t.accept, () => post(`/${x.id}/accept`).then(load).catch(err))}
          {btn(t.decline, () => post(`/${x.id}/decline`).then(load).catch(err), false)}</View>)}</View>}
      <View style={box}>{head(d?.max != null ? fill(t.count_max, { n, max: d.max }) : fill(t.count, { n }))}   {/* my friends */}
        {d && !n && <Text style={{ color: '#f1e2bf', fontSize: 14 }}>{t.empty}</Text>}
        {d?.friends.map((f) => <View key={f.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <View style={{ flex: 1 }}>
            <Text numberOfLines={1} style={{ color: '#fff3d6', fontSize: 15, fontWeight: '700' }}>{f.name}</Text>
            <Text numberOfLines={1} style={{ color: '#f1e2bf', fontSize: 12 }}>{ago(t, f.last_seen_at)}</Text></View>   {/* owner 12-02: no raid hint (the game picks, the cooldown stays hidden) */}
          {btn(sure === f.id ? t.remove_sure : t.remove, () => (sure === f.id ? post(`/${f.id}`, undefined, 'DELETE').then(() => { setSure(null); load(); }).catch(err) : setSure(f.id)), false)}
        </View>)}</View>
      <View style={box}>{head(t.my_code)}   {/* my code, to give to someone */}
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <Text selectable style={{ flex: 1, color: '#ffd36a', fontSize: 20, fontWeight: '800', letterSpacing: 1 }}>{d?.code ?? ''}</Text>
          {btn(t.copy, copy)}</View>
        <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>   {/* someone's code */}
          <TextInput value={code} onChangeText={setCode} placeholder={t.enter_code} placeholderTextColor="#9a8a6a" autoCapitalize="none" autoCorrect={false} maxLength={32}
            style={{ flex: 1, height: 40, borderRadius: 8, borderWidth: 1, borderColor: '#d6b25e', paddingHorizontal: 10, color: '#fff3d6', fontSize: 16, backgroundColor: 'rgba(0,0,0,0.35)' }} />
          {btn(t.add, send)}</View></View>
      {msg ? <Text style={{ color: '#ffd36a', textAlign: 'center' }}>{msg}</Text> : null}
    </ScrollView>
  </View>;
}

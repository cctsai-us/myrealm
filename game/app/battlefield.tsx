// 我的戰場 (owner 12-02): the won sorties whose loot still waits. Coins, gems and the bundles must be collected before
// the deadline (battle_rules.claim_minutes after the fight ended), else they are gone. 領取 puts the coins and gems into
// the wallet (they fly to the top bar); a closed bundle opens on a tap (up to the fight's picks). No event vaults.
// Data: GET /api/v1/player/battles/unclaimed, POST /api/v1/player/battle/{id}/claim, POST /api/v1/player/battle/{id}/open.
// Texts: the "battlefield" screen (admin); pictures (coin, gem, bundle) from the "home" and "battle" screens.
import { useEffect, useRef, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useFonts, TitanOne_400Regular } from '@expo-google-fonts/titan-one';
import Outlined from '../src/Outlined';
import { assetUrl, playerApi, publicApi } from '../src/api';
import { lang } from '../src/i18n';
import { hud, useTopBarHeight } from '../src/TopBar';
import type { Screen } from '../src/ScreenView';

type T4 = Record<string, string | null | undefined>;
type Bundle = { kind: string; amount: number };
type B = { id: string; place: { era?: T4; site?: T4; event?: T4 }; rewards: { coin?: number; gem?: number }; claimed: boolean;
           bundles: Bundle[]; opened: number[]; pick: number; claim_until: number | null };   // one waiting fight
const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || x.zh || '' : '');            // one language of a 4-language text
const hms = (ms: number) => { const t = Math.floor(ms / 1000); const h = Math.floor(t / 3600), m = Math.floor(t / 60) % 60, s = t % 60;
  return h ? `${h}:${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}` : `${m}:${String(s).padStart(2, '0')}`; };   // 11:59:05 / 9:05

export default function Page() {
  const [fonts] = useFonts({ TitanOne_400Regular });
  const barH = useTopBarHeight();                                    // start under the shared top bar
  const [list, setList] = useState<B[] | null>(null);                // waiting fights, newest first
  const [scr, setScr] = useState<Screen | null>(null);               // texts
  const [pics, setPics] = useState<Record<string, string | null>>({});   // coin, gem, bundle, bundle_open pictures
  const [now, setNow] = useState(Date.now());                        // the countdowns
  const [msg, setMsg] = useState('');
  const refs = useRef<Record<string, any>>({});                      // eslint-disable-line @typescript-eslint/no-explicit-any
  const load = () => playerApi<{ battles: B[] }>('/api/v1/player/battles/unclaimed').then((x) => setList(x.battles)).catch((e) => setMsg((e as Error).message));
  useEffect(() => {
    load();
    const t = setInterval(() => setNow(Date.now()), 1000);
    publicApi<Screen>(`/api/v1/screens/battlefield?lang=${lang()}`).then(setScr).catch(() => {});
    publicApi<Screen>(`/api/v1/screens/home?lang=${lang()}`).then((h) => setPics((o) => ({ ...o, coin: h.boxes.find((b) => b.id === 'hud_coin_icon')?.image ?? null }))).catch(() => {});
    publicApi<Screen>(`/api/v1/screens/battle?lang=${lang()}`).then((b) => setPics((o) => ({ ...o, ...Object.fromEntries(['gem', 'bundle', 'bundle_open'].map((k) => [k, b.boxes.find((x) => x.id === k)?.image ?? null])) }))).catch(() => {});
    return () => clearInterval(t);
  }, []);
  const t = (k: string) => scr?.texts[k] ?? '';
  const claim = (b: B) => playerApi<{ coin: number }>(`/api/v1/player/battle/${b.id}/claim`, { method: 'POST' })
    .then((r) => {
      refs.current[b.id]?.measureInWindow((x: number, y: number, w: number, h: number) =>   // the coins fly from this row to the top bar
        hud.fly({ kind: 'coin', from: { x: x + w / 2, y: y + h / 2 }, pieces: 6, total: r.coin, delay: 0 }));
      hud.refresh(); load();                                         // gems: the bar reads them again
    }).catch((e) => setMsg((e as Error).message));                   // 410: 戰利品已經消失
  const open = (b: B, i: number) => playerApi(`/api/v1/player/battle/${b.id}/open`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ i }) })
    .then(() => { hud.refresh(); load(); }).catch((e) => setMsg((e as Error).message));
  const icon = (u: string | null | undefined, size: number) => u ? <Image source={{ uri: assetUrl(u)! }} resizeMode="contain" style={{ width: size, height: size }} /> : null;
  const num = (n: number) => <Outlined size={15} font={fonts ? 'TitanOne_400Regular' : undefined} fill="#fff9d2" stroke="#321404" width={1.5}>{`+${n.toLocaleString('en-US')}`}</Outlined>;
  const shown = (list ?? []).filter((b) => b.claim_until === null || b.claim_until > now);   // past the deadline: gone at once

  return <View style={{ flex: 1, backgroundColor: '#1b1410', paddingTop: barH + 8 }}>
    <Text style={{ color: '#f6e7b8', fontSize: 20, fontWeight: '800', textAlign: 'center', marginBottom: 8 }}>{t('unclaimed')}</Text>
    <ScrollView contentContainerStyle={{ paddingHorizontal: 12, paddingBottom: 24, gap: 10 }}>
      {list && !shown.length && <Text style={{ color: '#cbb994', textAlign: 'center', marginTop: 30 }}>{t('empty')}</Text>}
      {shown.map((b) => { const left = b.pick - b.opened.length; const pay = !b.claimed && !!(b.rewards.coin || b.rewards.gem);
        return <View key={b.id} ref={(r) => { refs.current[b.id] = r; }}
          style={{ padding: 12, borderRadius: 12, backgroundColor: '#2b2017', borderWidth: 2, borderColor: '#c9a227', gap: 8 }}>
          <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
            <View style={{ flex: 1 }}>
              <Text numberOfLines={1} style={{ color: '#f6e7b8', fontSize: 13 }}>{[tx(b.place.era), tx(b.place.site)].filter(Boolean).join('·')}</Text>
              <Text numberOfLines={1} style={{ color: '#fff3d6', fontSize: 15, fontWeight: '800' }}>{tx(b.place.event)}</Text></View>
            {b.claim_until !== null ? <Text style={{ color: '#ffd36a', fontSize: 13, fontWeight: '800' }}>⏱ {hms(b.claim_until - now)}</Text> : null}
          </View>
          {pay && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 12 }}>
            {b.rewards.coin ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{icon(pics.coin, 22)}{num(b.rewards.coin)}</View> : null}
            {b.rewards.gem ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>{icon(pics.gem, 22)}{num(b.rewards.gem)}</View> : null}
            <View style={{ flex: 1 }} />
            <Pressable onPress={() => claim(b)} style={{ paddingHorizontal: 16, paddingVertical: 8, borderRadius: 999, backgroundColor: '#9f1d1d', borderWidth: 2, borderColor: '#e3c26a' }}>
              <Text style={{ color: '#fff3d6', fontWeight: '800' }}>{t('collect')}</Text></Pressable>
          </View>}
          {left > 0 && b.bundles.length > 0 && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
            {b.bundles.map((bu, i) => { const done = b.opened.includes(i);
              return <Pressable key={i} disabled={done} onPress={() => open(b, i)} style={{ width: 44, height: 44, alignItems: 'center', justifyContent: 'center' }}>
                {icon(done ? pics.bundle_open : pics.bundle, 40)}
                {done ? <View style={{ position: 'absolute', top: -4 }}>{num(bu.amount)}</View> : null}</Pressable>; })}
            <Text style={{ color: '#f1e2bf', fontSize: 13, marginLeft: 6 }}>{t('open_n').replace('{n}', String(left))}</Text>
          </View>}
        </View>; })}
    </ScrollView>
    {msg ? <Pressable onPress={() => setMsg('')} style={{ position: 'absolute', left: '15%', right: '15%', top: '45%', padding: 14, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.8)' }}><Text style={{ color: '#fff', textAlign: 'center' }}>{msg}</Text></Pressable> : null}
  </View>;
}

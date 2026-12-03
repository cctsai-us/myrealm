// The slot's real-time alerts (owner 11-29): two small rows; every interval the list scrolls one row (up or down, from
// the screen's styles.alerts); each row ends with a symbol button: ⚔ (counter attack -> 出擊準備) or → (results).
import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Image, Pressable, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import { assetUrl, playerApi } from './api';
import AddFriend from './AddFriend';
import { listen } from './live';                                    // 即時推播 (owner 12-02)                               // ＋好友 on a raid row (owner 12-02)

export type Alert = { kind: 'attacked' | 'ended_player' | 'ended_place' | 'robbed' | 'raided' | 'friend_request';   // raided: my raid ended (owner 12-02: just an event)
                      player?: string; name?: string; era?: string; site?: string; coins?: number };   // robbed: owner 12-01 (a raid took coins from my event vault)
type Cfg = { rows: number; direction: 'up' | 'down'; interval_ms: number; font?: string; size?: number };

export default function Alerts({ cfg, texts, icons, onAttack, onResult }: {
  cfg: Cfg; texts: Record<string, string>; icons: { attack: string | null; result: string | null };
  onAttack: () => void; onResult: (a: Alert) => void;
}) {
  const router = useRouter();                                        // friend_request -> 好友頁 (accept / decline there)
  const [list, setList] = useState<Alert[]>([]);
  const [top, setTop] = useState(0);                                 // the first row shown
  const [rowH, setRowH] = useState(0);
  const y = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const load = () => playerApi<{ alerts: Alert[] }>('/api/v1/player/alerts').then((r) => setList(r.alerts)).catch(() => {});
    load(); const id = setInterval(load, 60000);                       // the poll is only a fallback now
    const a = listen('alerts', load), f = listen('friends', load);      // 被搜寶, 好友邀請
    return () => { clearInterval(id); a(); f(); };
  }, []);
  useEffect(() => {
    if (list.length <= cfg.rows || !rowH) return;
    const id = setInterval(() => {
      const dir = cfg.direction === 'down' ? 1 : -1;
      Animated.timing(y, { toValue: dir * rowH, duration: 450, easing: Easing.out(Easing.cubic), useNativeDriver: true }).start(() => {
        y.setValue(0); setTop((t) => (t + (cfg.direction === 'down' ? list.length - 1 : 1)) % list.length);
      });
    }, cfg.interval_ms);
    return () => clearInterval(id);
  }, [list, rowH, cfg]);
  if (!list.length) return null;
  const line = (a: Alert) => (texts[`alert_${a.kind}`] || '').replace('{name}', a.name ?? '').replace('{era}', a.era ?? '').replace('{site}', a.site ?? '').replace('{coins}', a.coins != null ? a.coins.toLocaleString('en-US') : '');
  const shown = Array.from({ length: Math.min(list.length, cfg.rows + 1) }, (_, i) => list[(top + i + (cfg.direction === 'down' ? list.length - 1 : 0)) % list.length]);
  return (
    <View style={{ flex: 1, overflow: 'hidden', borderRadius: 8, backgroundColor: 'rgba(40,18,6,0.55)' }} onLayout={(e) => setRowH(e.nativeEvent.layout.height / cfg.rows)}>
      <Animated.View style={{ transform: [{ translateY: Animated.add(y, cfg.direction === 'down' ? -rowH : 0) }] }}>
        {shown.map((a, i) => (
          <View key={i} style={{ height: rowH, flexDirection: 'row', alignItems: 'center', paddingHorizontal: 8 }}>
            <Text numberOfLines={1} style={{ flex: 1, color: '#fff4d6', fontSize: cfg.size ?? 11, fontFamily: cfg.font, textShadowColor: '#2a1204', textShadowRadius: 2 }}>{line(a)}</Text>
            {a.kind === 'robbed' && <AddFriend id={a.player} size={(cfg.size ?? 11) - 1} />}   {/* the raider */}
            {a.kind !== 'raided' && <Pressable onPress={() => (a.kind === 'friend_request' ? router.push('/friends') : a.kind === 'attacked' || a.kind === 'robbed' ? onAttack() : onResult(a))} style={{ height: rowH * 0.86, aspectRatio: 1, marginLeft: 6 }}>
              {(a.kind === 'attacked' ? icons.attack : icons.result) ? <Image source={{ uri: assetUrl(a.kind === 'attacked' ? icons.attack : icons.result)! }} resizeMode="contain" style={{ flex: 1 }} />
                : <Text style={{ color: '#ffd84a', fontSize: (cfg.size ?? 11) + 2 }}>{a.kind === 'attacked' ? '⚔' : '→'}</Text>}
            </Pressable>}{/* a raid's line has no screen to open (owner 12-02) */}
          </View>))}
      </Animated.View>
    </View>
  );
}

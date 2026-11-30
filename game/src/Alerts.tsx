// The slot's real-time alerts (owner 11-29): two small rows; every interval the list scrolls one row (up or down, from
// the screen's styles.alerts); each row ends with a symbol button: ⚔ (counter attack -> 出擊準備) or → (results).
import { useEffect, useRef, useState } from 'react';
import { Animated, Easing, Image, Pressable, Text, View } from 'react-native';
import { assetUrl, playerApi } from './api';

export type Alert = { kind: 'attacked' | 'ended_player' | 'ended_place'; name?: string; era?: string; site?: string };
type Cfg = { rows: number; direction: 'up' | 'down'; interval_ms: number; font?: string; size?: number };

export default function Alerts({ cfg, texts, icons, onAttack, onResult }: {
  cfg: Cfg; texts: Record<string, string>; icons: { attack: string | null; result: string | null };
  onAttack: () => void; onResult: (a: Alert) => void;
}) {
  const [list, setList] = useState<Alert[]>([]);
  const [top, setTop] = useState(0);                                 // the first row shown
  const [rowH, setRowH] = useState(0);
  const y = useRef(new Animated.Value(0)).current;
  useEffect(() => {
    const load = () => playerApi<{ alerts: Alert[] }>('/api/v1/player/alerts').then((r) => setList(r.alerts)).catch(() => {});
    load(); const id = setInterval(load, 15000); return () => clearInterval(id);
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
  const line = (a: Alert) => (texts[`alert_${a.kind}`] || '').replace('{name}', a.name ?? '').replace('{era}', a.era ?? '').replace('{site}', a.site ?? '');
  const shown = Array.from({ length: Math.min(list.length, cfg.rows + 1) }, (_, i) => list[(top + i + (cfg.direction === 'down' ? list.length - 1 : 0)) % list.length]);
  return (
    <View style={{ flex: 1, overflow: 'hidden', borderRadius: 8, backgroundColor: 'rgba(40,18,6,0.55)' }} onLayout={(e) => setRowH(e.nativeEvent.layout.height / cfg.rows)}>
      <Animated.View style={{ transform: [{ translateY: Animated.add(y, cfg.direction === 'down' ? -rowH : 0) }] }}>
        {shown.map((a, i) => (
          <View key={i} style={{ height: rowH, flexDirection: 'row', alignItems: 'center', paddingHorizontal: 8 }}>
            <Text numberOfLines={1} style={{ flex: 1, color: '#fff4d6', fontSize: cfg.size ?? 11, fontFamily: cfg.font, textShadowColor: '#2a1204', textShadowRadius: 2 }}>{line(a)}</Text>
            <Pressable onPress={() => (a.kind === 'attacked' ? onAttack() : onResult(a))} style={{ height: rowH * 0.86, aspectRatio: 1, marginLeft: 6 }}>
              {(a.kind === 'attacked' ? icons.attack : icons.result) ? <Image source={{ uri: assetUrl(a.kind === 'attacked' ? icons.attack : icons.result)! }} resizeMode="contain" style={{ flex: 1 }} />
                : <Text style={{ color: '#ffd84a', fontSize: (cfg.size ?? 11) + 2 }}>{a.kind === 'attacked' ? '⚔' : '→'}</Text>}
            </Pressable>
          </View>))}
      </Animated.View>
    </View>
  );
}

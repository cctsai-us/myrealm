// 我的女僕 › 頭像 (owner 12-05): her full-body pictures in a carousel over the screen — swipe or the arrows; a tap on the
// dark background closes it — and under it her card as on the hire card: level, four stats, wage, persona line, unpaid days.
// Data: GET /api/v1/player/maids/{id}/pictures (setting maid_gallery_slots) + her row of GET /player/maids.
import { useEffect, useRef, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View, useWindowDimensions } from 'react-native';
import { assetUrl, playerApi } from './api';
import { dimStyle, useDim } from './overlay';                        // the same darkening as every pop-up
import MaidInfo from './MaidInfo';                                   // level, stats, wage (as the hire card)
import { MyMaid, fill, tx } from './maidKit';
import type { Screen } from './ScreenView';

export default function MaidGallery({ m, s, coin, onClose }: { m: MyMaid; s: Screen; coin: string | null; onClose: () => void }) {
  const t = (k: string) => s.texts[k] ?? '';
  const maidId = m.id, name = tx(m.name);
  const dim = useDim();
  const { width, height } = useWindowDimensions();
  const w = Math.min(width, 430) * 0.9;                              // one picture's width (the app is at most 430 wide)
  const [pics, setPics] = useState<{ slot: string; image: string }[] | null>(null);
  const [i, setI] = useState(0);                                     // the picture shown
  const sv = useRef<{ scrollTo: (o: { x: number; animated: boolean }) => void } | null>(null);   // the carousel (arrows scroll it)
  useEffect(() => { playerApi<{ pictures: { slot: string; image: string }[] }>(`/api/v1/player/maids/${maidId}/pictures`)
    .then((x) => setPics(x.pictures)).catch(() => setPics([])); }, [maidId]);
  const go = (n: number) => { if (!pics?.length) return; const k = (n + pics.length) % pics.length; setI(k); sv.current?.scrollTo({ x: k * w, animated: true }); };
  const arrow = (d: number, label: string) => <Pressable onPress={() => go(i + d)} style={{ paddingHorizontal: 14, paddingVertical: 6 }}>
    <Text style={{ color: '#ffe9a8', fontSize: 30, fontWeight: '900' }}>{label}</Text></Pressable>;
  return <Pressable onPress={onClose} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 150, alignItems: 'center', justifyContent: 'center' }}>
    <View pointerEvents="none" style={dimStyle(dim)} />
    <Pressable onPress={() => {}} style={{ width: w, alignItems: 'center', gap: 8 }}>
      <Text numberOfLines={1} style={{ color: '#ffe9a8', fontSize: 20, fontWeight: '800' }}>{name}</Text>
      <ScrollView ref={sv as never} horizontal pagingEnabled showsHorizontalScrollIndicator={false} style={{ width: w, height: height * 0.45 }}
        onMomentumScrollEnd={(e) => setI(Math.round(e.nativeEvent.contentOffset.x / w))}>
        {(pics ?? []).map((p) => <View key={p.slot} style={{ width: w, height: height * 0.45 }}>
          <Image source={{ uri: assetUrl(p.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /></View>)}
      </ScrollView>
      {!!pics?.length && <View style={{ flexDirection: 'row', alignItems: 'center' }}>
        {arrow(-1, '‹')}<Text style={{ color: '#fff3d6', fontSize: 15 }}>{`${i + 1} / ${pics.length}`}</Text>{arrow(1, '›')}</View>}
      <View style={{ alignSelf: 'stretch', borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.95)', padding: 12, gap: 8 }}>{/* her card (owner 12-05) */}
        <MaidInfo level={m.level} stats={m.stats} wage={m.wage || null} s={s} words={{ level: t('level'), wage: t('wage'), per_day: t('per_day') }} coin={coin} />
        {tx(m.intro) ? <Text style={{ color: '#f1e2bf', fontSize: 14, lineHeight: 20 }}>{tx(m.intro)}</Text> : null}{/* her persona line */}
        {m.unpaid_days > 0 && <Text style={{ color: '#ff8a7a', fontSize: 13 }}>{fill(t('unpaid'), { n: m.unpaid_days, x: m.debt.toLocaleString('en-US') })}</Text>}
      </View>
    </Pressable>
  </Pressable>;
}

// 邀約卡 (owner 12-01): after a won event, once the rewards and bundles are done, a reg-maid or a fig-maid asks to be
// hired. Her picture, name, level, four stats (as the battle panels), her persona line, daily wage, time left;
// 雇用 / 不用了. Closing without an answer keeps the offer until it ends (我的女僕 page shows it again).
// Data: battle.offer (server). Texts: the "battle" screen (admin, 4 languages). No words in code.
import { useEffect, useRef, useState } from 'react';
import { Animated, Image, Pressable, Text, View } from 'react-native';
import { Screen } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import MaidInfo from './MaidInfo';                               // level, stats, wage (shared with 我的女僕, owner 12-05)
import { hud } from './TopBar';

type T4 = Record<string, string | null | undefined>;
type St = { value: number | null; max: number; level?: number };
export type Offer = { id: string; kind: string; name: T4; level: number; stats: Record<string, St>; intro: T4; wage: number | null; image: string | null; expires_at: number };
const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || '' : '');            // one language of a 4-language text
const hms = (ms: number) => { const s = Math.max(0, Math.floor(ms / 1000)); const p = (n: number) => String(n).padStart(2, '0');
  return `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}`; };   // 23:59:12

export default function OfferCard({ offer, s, frame, onDone }: { offer: Offer; s: Screen; frame?: string | null; onDone: (joined: string | null) => void }) {
  const t = (k: string) => s.texts[k] ?? '';                          // the screen's words (admin)
  const name = tx(offer.name);
  const [now, setNow] = useState(Date.now());                         // the countdown
  const [busy, setBusy] = useState(false);                            // one tap at a time
  const [msg, setMsg] = useState('');
  const slide = useRef(new Animated.Value(0)).current;                // 0 below the screen -> 1 in place
  const shrink = useRef(new Animated.Value(1)).current;               // 雇用: the card shrinks towards the top right
  useEffect(() => { Animated.timing(slide, { toValue: 1, duration: 450, useNativeDriver: false }).start();
    const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  const left = offer.expires_at - now;
  const answer = (yes: boolean) => { if (busy) return; setBusy(true);
    playerApi(`/api/v1/player/offers/${offer.id}/${yes ? 'accept' : 'decline'}`, { method: 'POST' })
      .then(() => { hud.refresh();
        const a = yes ? Animated.timing(shrink, { toValue: 0, duration: 450, useNativeDriver: false }) : Animated.timing(slide, { toValue: 0, duration: 350, useNativeDriver: false });
        a.start(() => onDone(yes ? name : null)); })
      .catch((e) => { setMsg((e as Error).message); setBusy(false); }); };

  const button = (label: string, gold: boolean, onPress: () => void) => <Pressable disabled={busy} onPress={onPress}
    style={{ width: '42%', paddingVertical: 10, borderRadius: 10, alignItems: 'center', borderWidth: 2, borderColor: '#d6b25e',
             backgroundColor: gold ? '#c9932b' : 'rgba(40,24,12,0.9)', opacity: busy ? 0.6 : 1 }}>
    <Text style={{ color: gold ? '#2a1205' : '#fff3d6', fontSize: 17, fontWeight: '800', fontFamily: s.styles?.fonts?.title }}>{label}</Text></Pressable>;

  return <View style={{ flex: 1 }}>
    <Animated.View style={{ flex: 1, opacity: slide, transform: [{ translateY: slide.interpolate({ inputRange: [0, 1], outputRange: [400, 0] }) },
      { translateX: shrink.interpolate({ inputRange: [0, 1], outputRange: [140, 0] }) }, { translateY: shrink.interpolate({ inputRange: [0, 1], outputRange: [-300, 0] }) }, { scale: shrink }] }}>
      <View style={{ flex: 1, borderRadius: 14, borderWidth: 2, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.95)', padding: 14, gap: 10 }}>   {/* the green panel (as my side); a frame picture when one is picked (admin) */}
        {frame ? <Image source={{ uri: assetUrl(frame)! }} resizeMode="stretch" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} /> : null}
        <Text numberOfLines={1} style={{ color: '#ffe9a8', fontSize: 20, textAlign: 'center', fontFamily: s.styles?.fonts?.title }}>{t('offer_title').replace('{name}', name)}</Text>
        <View style={{ flex: 1, flexDirection: 'row', gap: 10 }}>
          <View style={{ width: '45%', borderRadius: 10, overflow: 'hidden', backgroundColor: 'rgba(0,0,0,0.35)', borderWidth: 1, borderColor: 'rgba(214,178,94,0.6)' }}>
            {offer.image ? <Image source={{ uri: assetUrl(offer.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</View>   {/* her era picture (07) */}
          <View style={{ flex: 1, justifyContent: 'center' }}>
            <MaidInfo level={offer.level} stats={offer.stats} wage={offer.wage} s={s}
              words={{ level: t('level'), wage: t('offer_wage'), per_day: t('offer_per_day') }} coin={s.boxes.find((b) => b.id === 'reward_coins')?.image ?? null} /></View>
        </View>
        {tx(offer.intro) ? <Text numberOfLines={2} style={{ color: '#f1e2bf', fontSize: 14, lineHeight: 20 }}>{tx(offer.intro)}</Text> : null}   {/* her persona line; none = no line */}
        <Text style={{ color: '#ffd36a', fontSize: 13, textAlign: 'center' }}>{t('offer_left').replace('{time}', hms(left))}</Text>
        <View style={{ flexDirection: 'row', justifyContent: 'space-evenly' }}>
          {button(t('offer_decline'), false, () => answer(false))}{button(t('offer_hire'), true, () => answer(true))}</View>
        {msg ? <Text style={{ color: '#ffb4a8', fontSize: 13, textAlign: 'center' }}>{msg}</Text> : null}
      </View>
    </Animated.View>
  </View>;
}

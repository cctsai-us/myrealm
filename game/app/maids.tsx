// 我的女僕 (owner 12-01): the open offers on top (看看 opens the same hire card as the battle result), then my maids two
// per row: picture, name, level, four thin bars, daily wage, state (可出擊 / 出擊中 / 上課中 + time / 欠薪 n 天).
// Tap a maid: her card with 上課 / 用寶石立刻上完 (src/MaidCard). Header: how many and today's wages together.
// Data: GET /api/v1/player/maids. Texts: the "maids" screen; the hire card's texts: the "battle" screen (admin).
import { useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useFonts, TitanOne_400Regular } from '@expo-google-fonts/titan-one';
import Outlined from '../src/Outlined';
import OfferCard, { Offer } from '../src/OfferCard';
import MaidCard, { MyMaid, StatRows, Training, fill, hms, tx } from '../src/MaidCard';
import { assetUrl, playerApi, publicApi } from '../src/api';
import { lang } from '../src/i18n';
import { useTopBarHeight } from '../src/TopBar';
import type { Screen } from '../src/ScreenView';
import { listen } from '../src/live';                              // 即時推播 (owner 12-02)

type Data = { maids: MyMaid[]; offers: Offer[]; training: Training };

export default function Page() {
  useFonts({ TitanOne_400Regular, AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf') });
  const barH = useTopBarHeight();                                    // start under the shared top bar
  const [d, setD] = useState<Data | null>(null);
  const [scr, setScr] = useState<Screen | null>(null);               // this page's texts
  const [bat, setBat] = useState<Screen | null>(null);               // the hire card's texts and coin icon (battle screen)
  const [coinIcon, setCoinIcon] = useState<string | null>(null);
  const [offer, setOffer] = useState<Offer | null>(null);            // the hire card that is open
  const [open, setOpen] = useState<string | null>(null);             // the maid card that is open (id)
  const [now, setNow] = useState(Date.now());                        // countdowns
  const [msg, setMsg] = useState('');
  const load = () => playerApi<Data>('/api/v1/player/maids').then(setD).catch((e) => setMsg((e as Error).message));
  useEffect(() => {
    load();
    publicApi<Screen>(`/api/v1/screens/maids?lang=${lang()}`).then(setScr).catch(() => {});
    publicApi<Screen>(`/api/v1/screens/battle?lang=${lang()}`).then(setBat).catch(() => {});
    publicApi<Screen>(`/api/v1/screens/home?lang=${lang()}`).then((h) => setCoinIcon(h.boxes.find((b) => b.id === 'hud_coin_icon')?.image ?? null)).catch(() => {});
    const id = setInterval(() => setNow(Date.now()), 1000);
    const stop = listen('maids', load);                                 // a new hiring offer
    return () => { clearInterval(id); stop(); };
  }, []);
  if (!scr) return <View style={{ flex: 1, backgroundColor: '#1b1410' }} />;
  const t = (k: string) => scr.texts[k] ?? '';
  const num = (n: number, size = 15) => <Outlined size={size} font="TitanOne_400Regular" fill="#fff9d2" stroke="#321404" width={1.2}>{n.toLocaleString('en-US')}</Outlined>;
  const coin = (px: number) => coinIcon ? <Image source={{ uri: assetUrl(coinIcon)! }} resizeMode="contain" style={{ width: px, height: px }} /> : null;
  const total = (d?.maids ?? []).reduce((a, m) => a + (m.wage || 0), 0);
  const state = (m: MyMaid) => m.training ? fill(t('in_class'), { time: hms(m.training.until - now) }) : m.busy ? t('busy') : t('ready');
  const sel = d?.maids.find((m) => m.id === open);

  return <View style={{ flex: 1, backgroundColor: '#1b1410' }}>
    <ScrollView contentContainerStyle={{ paddingTop: barH + 8, paddingHorizontal: 10, paddingBottom: 30, gap: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 4 }}>
        <Text style={{ color: '#f6e7b8', fontSize: 22, fontFamily: 'AoyagiReishoTitle' }}>{t('title')} <Text style={{ fontSize: 15 }}>{fill(t('count'), { n: d?.maids.length ?? 0 })}</Text></Text>
        {total > 0 && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>   {/* only once wages are set (maid_wage_by_level) */}
          <Text style={{ color: '#f1e2bf', fontSize: 13 }}>{t('wage_total')}</Text>{coin(18)}{num(total, 14)}</View>}
      </View>
      {!!d?.offers.length && <View style={{ borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.9)', padding: 10, gap: 8 }}>   {/* 邀約 */}
        <Text style={{ color: '#ffe9a8', fontSize: 16, fontWeight: '800' }}>{t('offers')}</Text>
        {d.offers.map((o) => <View key={o.id} style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
          <View style={{ width: 40, height: 40, borderRadius: 999, overflow: 'hidden', borderWidth: 2, borderColor: '#d6b25e', backgroundColor: '#222' }}>
            {o.image ? <Image source={{ uri: assetUrl(o.image)! }} resizeMode="cover" style={{ width: '100%', height: '300%' }} /> : null}</View>   {/* her head (top of the picture) */}
          <View style={{ flex: 1 }}>
            <Text numberOfLines={1} style={{ color: '#fff3d6', fontSize: 15, fontWeight: '700' }}>{tx(o.name)}  <Text style={{ fontSize: 13 }}>{`${t('level')} ${o.level}`}</Text></Text>
            <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
              {o.wage ? <>{coin(14)}{num(o.wage, 12)}<Text style={{ color: '#f1e2bf', fontSize: 12 }}>{t('per_day')}  </Text></> : null}
              <Text style={{ color: '#ffd36a', fontSize: 12 }}>{fill(t('left'), { time: hms(o.expires_at - now) })}</Text></View>
          </View>
          <Pressable onPress={() => setOffer(o)} style={{ paddingHorizontal: 14, paddingVertical: 6, borderRadius: 8, backgroundColor: '#c9932b', borderWidth: 1.5, borderColor: '#ffd36a' }}>
            <Text style={{ color: '#2a1205', fontSize: 14, fontWeight: '800' }}>{t('look')}</Text></Pressable>
        </View>)}
      </View>}
      {d && !d.maids.length && <Text style={{ color: '#f1e2bf', textAlign: 'center', marginTop: 40 }}>{t('empty')}</Text>}
      <View style={{ flexDirection: 'row', flexWrap: 'wrap', justifyContent: 'space-between', rowGap: 10 }}>   {/* two per row */}
        {d?.maids.map((m) => <Pressable key={m.id} onPress={() => setOpen(m.id)} style={{ width: '48.5%', borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.9)', padding: 8, gap: 6 }}>
          <View style={{ height: 170, borderRadius: 8, overflow: 'hidden', backgroundColor: 'rgba(0,0,0,0.35)' }}>
            {m.image ? <Image source={{ uri: assetUrl(m.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%', opacity: m.training || m.busy ? 0.6 : 1 }} /> : null}</View>
          <Text numberOfLines={1} style={{ color: '#ffe9a8', fontSize: 15, fontWeight: '800' }}>{tx(m.name)}  <Text style={{ color: '#fff3d6', fontSize: 12 }}>{`${t('level')} ${m.level}`}</Text></Text>
          <StatRows m={m} s={scr} size={11} />
          {m.wage > 0 && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>
            <Text style={{ color: '#f1e2bf', fontSize: 12 }}>{t('wage')}</Text>{coin(14)}{num(m.wage, 12)}</View>}
          <Text style={{ color: m.training ? '#ffd36a' : m.busy ? '#9fd3ff' : '#8fe3a8', fontSize: 12, fontWeight: '700' }}>{state(m)}</Text>
          {m.unpaid_days > 0 && <Text style={{ color: '#ff8a7a', fontSize: 12 }}>{fill(t('unpaid'), { n: m.unpaid_days })}</Text>}
        </Pressable>)}
      </View>
      {msg ? <Text style={{ color: '#ffb4a8', textAlign: 'center' }}>{msg}</Text> : null}
    </ScrollView>
    {sel && <MaidCard m={sel} s={scr} training={d!.training} coinIcon={coinIcon} onClose={() => setOpen(null)} onChanged={load} />}
    {offer && bat && <Pressable onPress={() => setOffer(null)} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.6)', zIndex: 60 }}>   {/* the same hire card as the battle result; a tap outside closes it (the offer stays) */}
      <Pressable onPress={() => {}} style={{ position: 'absolute', left: '6%', right: '6%', top: barH + 20, height: '62%' }}>
        <OfferCard offer={offer} s={bat} onDone={() => { setOffer(null); load(); }} /></Pressable></Pressable>}
  </View>;
}

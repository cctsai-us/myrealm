// 我的女僕 (owner 12-01; 12-05): my maids in a table, then the open offers (看看 opens the same hire card as the battle
// result): 頭像 | 體力 | 力量 | 智慧 | 耐力, each stat "Lv / value" with [+]. Tap the 頭像: her full-body
// pictures in a carousel (src/MaidGallery). [+] on a stat: the class pop-up (src/TrainPop); in class: the countdown
// instead; no classes left at her level: grey. 體力 [+]: grey (food from the inventory, later). Header: count + wages.
// Data: GET /api/v1/player/maids. Texts: the "maids" screen; the hire card's texts: the "battle" screen (admin).
import { useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useFonts, TitanOne_400Regular } from '@expo-google-fonts/titan-one';
import Outlined from '../src/Outlined';
import OfferCard, { Offer } from '../src/OfferCard';
import MaidGallery from '../src/MaidGallery';                     // 頭像 -> full-body carousel (owner 12-05)
import TrainPop from '../src/TrainPop';                           // [+] -> the class pop-up (owner 12-05)
import Store from '../src/Store';                                 // the fee's [+]: buy coins
import { MyMaid, STATS, TRAINABLE, fill, hms, tx } from '../src/maidKit';
import { assetUrl, playerApi, publicApi } from '../src/api';
import { lang } from '../src/i18n';
import { useTopBarHeight } from '../src/TopBar';
import type { Screen } from '../src/ScreenView';
import { listen } from '../src/live';                              // 即時推播 (owner 12-02)

type Data = { maids: MyMaid[]; offers: Offer[]; training: { gems_per_hour: number | null } | null };

export default function Page() {
  useFonts({ TitanOne_400Regular, AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf') });
  const barH = useTopBarHeight();                                    // start under the shared top bar
  const [d, setD] = useState<Data | null>(null);
  const [scr, setScr] = useState<Screen | null>(null);               // this page's texts
  const [bat, setBat] = useState<Screen | null>(null);               // the hire card's texts and coin icon (battle screen)
  const [coinIcon, setCoinIcon] = useState<string | null>(null);
  const [offer, setOffer] = useState<Offer | null>(null);            // the hire card that is open
  const [gal, setGal] = useState<MyMaid | null>(null);               // whose pictures are open
  const [pop, setPop] = useState<{ m: MyMaid; stat: string } | null>(null);   // the class pop-up
  const [store, setStore] = useState(false);                         // the shop over this screen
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
  const cell = { flex: 1, alignItems: 'center' as const, justifyContent: 'center' as const, paddingVertical: 6 };   // one stat column

  return <View style={{ flex: 1, backgroundColor: '#1b1410' }}>
    <ScrollView contentContainerStyle={{ paddingTop: barH + 8, paddingHorizontal: 10, paddingBottom: 30, gap: 10 }}>
      <View style={{ flexDirection: 'row', alignItems: 'center', justifyContent: 'space-between', paddingHorizontal: 4 }}>
        <Text style={{ color: '#f6e7b8', fontSize: 22, fontFamily: 'AoyagiReishoTitle' }}>{t('title')} <Text style={{ fontSize: 15 }}>{fill(t('count'), { n: d?.maids.length ?? 0 })}</Text></Text>
        {total > 0 && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 4 }}>   {/* only once wages are set (maid_wage_by_level) */}
          <Text style={{ color: '#f1e2bf', fontSize: 13 }}>{t('wage_total')}</Text>{coin(18)}{num(total, 14)}</View>}
      </View>
      {d && !d.maids.length && <Text style={{ color: '#f1e2bf', textAlign: 'center', marginTop: 40 }}>{t('empty')}</Text>}
      {!!d?.maids.length && <View style={{ borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.9)', overflow: 'hidden' }}>
        <View style={{ flexDirection: 'row', backgroundColor: 'rgba(0,0,0,0.35)' }}>{/* the header row */}
          <View style={{ width: 70 }} />{STATS.map((k) => <View key={k} style={cell}><Text style={{ color: '#ffe9a8', fontSize: 13, fontWeight: '800' }}>{t(k)}</Text></View>)}</View>
        {d.maids.map((m) => <View key={m.id} style={{ flexDirection: 'row', alignItems: 'center', borderTopWidth: 1, borderColor: 'rgba(214,178,94,0.35)' }}>
          <Pressable onPress={() => setGal(m)} style={{ width: 70, alignItems: 'center', paddingVertical: 6, gap: 2 }}>{/* 頭像 -> carousel */}
            <View style={{ width: 58, height: 58, borderRadius: 999, overflow: 'hidden', borderWidth: 2, borderColor: '#d6b25e', backgroundColor: '#2a2018' }}>
              {m.image ? <Image source={{ uri: assetUrl(`${m.image}/crop?part=head&size=160`)! }} resizeMode="cover" style={{ width: '100%', height: '100%' }} /> : null}</View>{/* owner 12-05: head and shoulders (the same cut as 出擊準備's carousel) */}
            <Text numberOfLines={1} style={{ color: '#fff3d6', fontSize: 11, maxWidth: 66 }}>{tx(m.name)}</Text>
            {m.unpaid_days > 0 && <Text style={{ color: '#ff8a7a', fontSize: 10, textAlign: 'center', maxWidth: 66 }}>{fill(t('unpaid'), { n: m.unpaid_days, x: m.debt.toLocaleString('en-US') })}</Text>}</Pressable>{/* owner 12-05: 欠薪 n 天，共 $X */}
          {STATS.map((k) => { const v = m.stats[k]; const c = m.classes?.[k];
            const inClass = m.training?.stat === k;                     // her class is this stat: the countdown instead of [+]
            const can = (TRAINABLE as readonly string[]).includes(k) && !!c && c.left > 0 && !m.training && !m.busy;
            return <View key={k} style={cell}>
              <Text style={{ color: '#f1e2bf', fontSize: 11 }}>{`${t('level')} ${v?.level ?? m.level}`}</Text>
              <Outlined size={15} font="TitanOne_400Regular" fill="#fff9d2" stroke="#321404" width={1.2}>{String(v?.value ?? '—')}</Outlined>
              {inClass ? <Text style={{ color: '#ffd36a', fontSize: 11 }}>{hms(m.training!.until - now)}</Text>
                : <Pressable disabled={!can} onPress={() => setPop({ m, stat: k })} style={{ marginTop: 2, width: 24, height: 24, borderRadius: 999, alignItems: 'center', justifyContent: 'center',
                    backgroundColor: can ? '#c9932b' : 'rgba(120,120,120,0.6)', borderWidth: 1.5, borderColor: can ? '#ffd36a' : 'rgba(200,200,200,0.5)' }}>
                    <Text style={{ color: can ? '#2a1205' : '#ddd', fontSize: 16, fontWeight: '900', lineHeight: 18 }}>＋</Text></Pressable>}
            </View>; })}
        </View>)}
      </View>}
      {!!d?.offers.length && <View style={{ borderRadius: 12, borderWidth: 1.5, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.9)', padding: 10, gap: 8 }}>   {/* 邀約 (owner 12-05: under the table) */}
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
      {msg ? <Text style={{ color: '#ffb4a8', textAlign: 'center' }}>{msg}</Text> : null}
    </ScrollView>
    {gal && <MaidGallery m={gal} s={scr} coin={coinIcon} onClose={() => setGal(null)} />}
    {pop && !store && <TrainPop m={pop.m} stat={pop.stat} s={scr} onClose={() => setPop(null)} onGold={() => setStore(true)} onDone={() => { setPop(null); load(); }} />}
    {store && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 160 }}><Store onClose={() => setStore(false)} /></View>}
    {offer && bat && <Pressable onPress={() => setOffer(null)} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.6)', zIndex: 60 }}>   {/* the same hire card as the battle result; a tap outside closes it (the offer stays) */}
      <Pressable onPress={() => {}} style={{ position: 'absolute', left: '6%', right: '6%', top: barH + 20, height: '62%' }}>
        <OfferCard offer={offer} s={bat} onDone={() => { setOffer(null); load(); }} /></Pressable></Pressable>}
  </View>;
}

// 出擊準備 (owner 11-29), over the home tab: drawn from the "sortie" screen (admin sketchboard); the card shows the picked maid (picture, name,
// strength, endurance from GET /api/v1/player/sortie), the members row is a carousel of all of them. Frames are the
// screen's picture slots (media pool); until one is picked a plain stand-in is drawn so the layout still reads.
import Outlined from './Outlined';
import { useEffect, useRef, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import Store from './Store';
import Inbox from './Inbox';                                         // the envelope's inbox (owner 12-04)
import { dimStyle, useDim } from './overlay';                        // owner 12-05: the same darkening for every pop-up
import Battle from './Battle';
import Avatar, { AvatarStyle } from './Avatar';                      // owner 12-05: the foe's round picture in the Attack pop-up
import { hud } from './TopBar';
import { useFonts } from 'expo-font';

const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const COLOR = { strength: '#c0392b', intelligence: '#2f6fb5', endurance: '#2e8b57', stamina: '#d08a1e' } as const;   // each stat's own colour: bar fill and level square   // owner 11-29: all four
type Stat = (typeof STATS)[number];
type M = { id: string; image: string; name: Record<string, string>; stats: Record<Stat, { value: number | null; max: number; level?: number }> };
type N4 = Record<string, string | null> | null;
type Foe = { nickname: string; picture: string | null; era: N4; site: N4; event: N4; prefer?: string | null } | null;
type Pop = { preview: string; foe: { nickname: string | null; picture: string | null }; payout: number; fee: number; coin: number; short: boolean };   // POST /battle/preview (owner 12-05)
type Data = { maids: M[]; foe: Foe; after_spin: string; cost: number | null; balances: { coin: number; gem: number; sortie?: number } };   // sortie: attacks left
const FRAMES = new Set(['foe_frame', 'supply_button', 'hud_coin_frame', 'hud_gem_frame', 'envelope', 'cost_box', 'card', 'close', 'portrait', 'member_tray', 'go_button', 'back_button']);
const STANDIN: Record<string, object> = {                            // until a frame picture is picked (sketchboard)
  hud_coin_frame: { backgroundColor: 'rgba(30,20,10,0.75)', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 999 },
  hud_gem_frame: { backgroundColor: 'rgba(30,20,10,0.75)', borderColor: '#3fae6a', borderWidth: 1.5, borderRadius: 999 },
  envelope: { backgroundColor: 'rgba(30,20,10,0.75)', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 8 },
  foe_frame: { backgroundColor: '#fff7e6', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 999 },
  supply_button: { backgroundColor: '#d9822b', borderColor: '#e3c26a', borderWidth: 1.5, borderRadius: 8 },
  cost_box: { backgroundColor: '#fff7e6', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 8 },
  card: { backgroundColor: '#fbf6ea', borderColor: '#8b1a1a', borderWidth: 4, borderRadius: 14 },
  portrait: { backgroundColor: '#e4efe4', borderColor: '#c9a227', borderWidth: 2, borderRadius: 6 },
  name_tag: { backgroundColor: '#fffaf0', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 6 },
  member_tray: { backgroundColor: '#2b2b33', borderColor: '#c9a227', borderWidth: 2, borderRadius: 8 },
  go_button: { backgroundColor: '#9f1d1d', borderColor: '#e3c26a', borderWidth: 2, borderRadius: 999 },
  back_button: { backgroundColor: '#1f1f24', borderColor: '#c9a227', borderWidth: 1.5, borderRadius: 999 },
  close: { backgroundColor: '#5a2a1a', borderColor: '#e3c26a', borderWidth: 2, borderRadius: 999 },
};

export default function Sortie({ onClose, target, raid }: { onClose: () => void; target?: { era: string; event: string; rift?: string | null; level?: number | null }; raid?: boolean }) {   // raid: 搜寶 mode (owner 12-02: the game picks the victim)   // target: that event's sortie (its scene's 3rd page)   // drawn over the home tab (no route: static hosting opens index.html)
  useFonts({ AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf'), LuckiestGuy: require('../assets/fonts/LuckiestGuy.ttf') });   // + Go! button font (owner 11-29: Luckiest Guy, Google Fonts, Apache-2.0)
    // 隸書 title: only the letters of era/site names (script/font_subset.py)
  const [d, setD] = useState<Data | null>(null);
  const [pick, setPick] = useState(0);
  const [msg, setMsg] = useState('');
  const dim = useDim();                                              // the slot behind goes darker (owner 12-05: overlay_rules.dim, was the screen's bg_dim)
  const [store, setStore] = useState(false);                         // 商店 over this screen
  const [inbox, setInbox] = useState(false);                         // the envelope's inbox over this screen (owner 12-04)
  const [fight, setFight] = useState<string | null>(null);           // 對戰中: the maid sent (owner 11-30: Go! opens it)
  const texts = useRef<Record<string, string>>({});                  // the sortie screen's texts (admin)
  const scr = useRef<Screen | null>(null);                           // the screen (fonts, avatar colours) for the pop-up
  const [pop, setPop] = useState<Pop | null>(null);                  // owner 12-05: the Attack pop-up (foe, payout, fee)
  const attackMode = !raid && !target;                               // ⚔ Attack (no event): Go! opens the pop-up first
  const goFight = async () => {                                       // owner 12-01: Go! pays the fee and one attack; the server decides the fight
    if (!m) return;
    if (noAtk) { setMsg(texts.current.no_attacks ?? ''); return; }  // 沒有出擊次數 (screen text, admin)
    if (attackMode) {                                                // owner 12-05: Go! draws the foe and shows what it costs / pays
      try { setPop(await playerApi<Pop>('/api/v1/player/battle/preview', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ maid: m.id }) })); }
      catch (e) { setMsg((e as Error).message); }
      return;
    }
    try {
      await playerApi(raid ? '/api/v1/player/raid' : '/api/v1/player/battle', { method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(raid ? { maid: m.id } : { maid: m.id, era: target?.era ?? null, event: target?.event ?? null, rift_id: target?.rift ?? null, rift_level: target?.level ?? null }) });
      hud.refresh();                                                   // counters went down
      setFight(m.id);                                                  // the battle screen reads /battle/current (owner 12-03: a raid too, on its raid screen)
    } catch (e) { setMsg((e as Error).message); }                     // a fight still on / not enough coins or attacks
  };
  const attackGo = async () => {                                     // Attack! in the pop-up: the fight with the foe shown
    if (!m || !pop || pop.short) return;
    try {
      await playerApi('/api/v1/player/battle', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ maid: m.id, preview: pop.preview }) });
      hud.refresh(); setPop(null); setFight(m.id);
    } catch (e) { setPop(null); setMsg((e as Error).message); }       // e.g. the draw timed out: Go! again
  };
  const strip = useRef<any>(null);  // eslint-disable-line @typescript-eslint/no-explicit-any
                                  // the carousel
  const [itemW, setItemW] = useState(0);                             // one carousel item + gap (px)
  const [slots, setSlots] = useState<{ off: string | null; on: string | null }>({ off: null, on: null });   // member frame pictures
  useEffect(() => { playerApi<Data>(target ? `/api/v1/player/sortie?era=${encodeURIComponent(target.era)}&event=${encodeURIComponent(target.event)}${target.rift ? `&rift=${encodeURIComponent(target.rift)}&level=${target.level ?? ''}` : ''}` : '/api/v1/player/sortie').then(setD).catch((e) => setMsg((e as Error).message)); }, []);
  const m = d?.maids[pick];
  const nm = (x: N4) => (x ? x[lang()] || x.zh_tw || x.zh || '' : '');   // era / site / event names
  const name = (x?: M) => (x ? x.name[lang()] || x.name.zh_tw || '' : '');
  const home = onClose;                                              // back to the slot
  const noAtk = !raid && !!d && (d.balances.sortie ?? 0) < 1;        // owner 12-02: no attacks left -> grey Go!, a tap says why
  const short = noAtk || (!raid && !attackMode && !!d && d.cost != null && d.balances.coin < d.cost) || (!!raid && !!m && (m.stats.stamina.value ?? 0) <= 0);   // not enough coins (sortie) / no stamina (raid): grey Go!
  const go = (i: number) => {                                        // ‹ › : the next maid onto the card, the carousel follows
    if (!d?.maids.length) return;
    const k = (i + d.maids.length) % d.maids.length; setPick(k);
    strip.current?.scrollTo({ x: Math.max(0, k - 1) * itemW, animated: true });
  };
  const place = (full: boolean) => [d?.foe?.era, d?.foe?.site, ...(full ? [d?.foe?.event] : [])].map((x) => nm(x ?? null)).filter(Boolean).join('·');

  const [pics, setPics] = useState<Record<string, string | null>>({});   // frame pictures picked on the sketchboard
  const has = (id: string) => !!pics[id];                            // its frame has a picture: no stand-in text
  const renderBox = (b: ScreenBox, s: Screen) => {
    texts.current = s.texts;                                         // for Go!'s message outside the boxes
    scr.current = s;                                                 // the pop-up's fonts / colours
    if (pics[b.id] === undefined) setTimeout(() => setPics((x) => ({ ...x, [b.id]: b.image })), 0);
    if (b.id === 'member_slot' || b.id === 'member_slot_on') {       // used by the carousel, not drawn here
      if ((b.id === 'member_slot' ? slots.off : slots.on) !== b.image) setTimeout(() => setSlots((x) => ({ ...x, [b.id === 'member_slot' ? 'off' : 'on']: b.image })), 0);
      return null;
    }
    if (b.id === 'go_button_off') return null;                       // the grey picture: drawn in go_button's place when coins are short
    if (b.id === 'go_button' && short && pics.go_button_off)         // not enough coins: the grey sortie button
      return <Image source={{ uri: assetUrl(pics.go_button_off)! }} resizeMode="contain" style={{ flex: 1 }} />;
    const stat = STATS.find((k) => b.id === k || b.id === `icon_${k}` || b.id === `bar_${k}`);
    if (stat && b.id === `icon_${stat}`)                             // icon frame; no picture yet: its label
      return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center', ...(b.image ? {} : { backgroundColor: '#fffaf0', borderColor: '#c9a227', borderWidth: 1, borderRadius: 4 }),
                            ...(d?.foe?.prefer === stat ? { borderRadius: 6, shadowColor: '#ffb703', shadowOpacity: 1, shadowRadius: 8, borderWidth: 2, borderColor: '#ffd65a' } : {}) }}>   {/* owner 12-01: the scene's preferred stat glows */}
        {b.image && <Image source={{ uri: assetUrl(b.image)! }} resizeMode="stretch" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} />}
        <Text adjustsFontSizeToFit numberOfLines={1} style={{ fontSize: 13, lineHeight: 15, fontWeight: '800', color: '#3a2a1a' }}>{s.texts[stat]}</Text>
        {m?.stats[stat].level != null && <View style={{ position: 'absolute', right: -25, top: '50%', marginTop: -10.5, width: 21, height: 21, borderRadius: 5, backgroundColor: COLOR[stat], borderWidth: 1.5, borderColor: '#3a1a08', alignItems: 'center', justifyContent: 'center', overflow: 'hidden' }}>   {/* the stat's level: a number on a square in the stat's own colour, shaped like the gold's + (owner 11-29) */}
          <View style={{ position: 'absolute', top: 0, left: 0, right: 0, height: '45%', backgroundColor: 'rgba(255,255,255,0.28)' }} />   {/* the + button's light top bevel */}
          <Outlined size={12} font={s.styles?.fonts?.number} fill="#ffffff" stroke="#2a1205" width={1.2}>{String(m.stats[stat].level)}</Outlined></View>}</View>;   {/* the label on its badge; a tight line height keeps the CJK glyphs in the badge's middle */}
    if (raid && b.id === 'supply_button') return null;              // 搜寶: no fee, no supply button
    if (FRAMES.has(b.id) && !b.image) return <View style={{ flex: 1, ...STANDIN[b.id] }} />;   // stand-in frame
    if (stat && b.id === `bar_${stat}`) {                            // stat bar: track (frame) + fill = value / her max
      const x = m?.stats[stat]; const fill = x && x.max ? Math.max(0, Math.min(1, (x.value ?? 0) / x.max)) : 0;
      return <View style={{ flex: 1, justifyContent: 'center' }}>
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="stretch" style={{ position: 'absolute', inset: 0 }} /> : <View style={{ position: 'absolute', inset: 0, backgroundColor: '#e7dfcf', borderRadius: 999 }} />}
        <View style={{ width: `${fill * 100}%`, height: '70%', borderRadius: 999, backgroundColor: COLOR[stat] }} />
      </View>;
    }
    switch (b.id) {
      case 'title': {                                                 // the era, inside the Go! button (owner 11-29: target and Go! look like one thing)
        const t = raid ? s.texts.raid_title : nm(d?.foe?.era ?? null) || s.texts.title;   // the era only (owner 11-29); raid: 搜寶 (no target shown before Go!)
        return <Pressable disabled={short && !noAtk} onPress={goFight} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>   {/* part of the button: same tap */}
          <Outlined size={24} font={s.styles?.fonts?.title} fill={short ? '#e6e6e6' : '#fff9d2'} stroke="#321404" width={2} drop="#210d02">{t}</Outlined></Pressable>;
      }
      case 'supply': if (raid) return null; return <Pressable onPress={() => setStore(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{has('supply_button') ? null : <Text style={{ color: '#fff', fontSize: 18, fontWeight: '900' }}>＋</Text>}</Pressable>;
      case 'coin_plus': case 'gem_plus': return <Pressable onPress={() => setStore(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{has(b.id === 'coin_plus' ? 'hud_coin_frame' : 'hud_gem_frame') ? null : b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : <Text style={{ color: '#ffd36a', fontSize: 18, fontWeight: '900' }}>＋</Text>}</Pressable>;
      case 'prev': case 'next': return <Pressable onPress={() => go(pick + (b.id === 'prev' ? -1 : 1))} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{has(b.id === 'prev' ? 'arrow_left' : 'arrow_right') ? null : <Text style={{ color: '#e3c26a', fontSize: 22, fontWeight: '900' }}>{b.id === 'prev' ? '‹' : '›'}</Text>}</Pressable>;
      case 'maid_image': return m ? (                                  // upper body (owner 11-29): the top half of her full-body picture
        <View style={{ flex: 1, overflow: 'hidden' }}>
          <Image source={{ uri: assetUrl(`${m.image}/crop?part=upper&size=1024`)! }} resizeMode="cover" style={{ width: '100%', height: '100%' }} />   {/* owner 12-02: cut to her, sharp */}
        </View>) : null;
      case 'strength': case 'intelligence': case 'endurance': case 'stamina':
        return <View style={{ flex: 1, justifyContent: 'center' }}><Text numberOfLines={1} style={{ textAlign: 'right', fontSize: 17, lineHeight: 20, color: '#3a2a1a', fontFamily: s.styles?.fonts?.number }}>{m?.stats[b.id].value ?? '—'}</Text></View>;   // right-aligned, middle of the bar
      case 'raid_info': return null;                                // owner 12-02: nothing about the raid before Go!
      case 'cost': if (raid) return null;                            // 搜寶: no fee, and never an amount (owner 12-02)
        return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>   {/* 出擊經費: the number only, centred; same look as the slot's gold (owner 11-29) */}
        <Outlined size={15} font={s.styles?.fonts?.number} fill={short ? '#ff8a7a' : '#fff9d2'} stroke="#321404" width={1.5} drop="#210d02">{d && d.cost != null ? d.cost.toLocaleString() : '—'}</Outlined>
      </View>;
      case 'pick_name': return m ? <View style={{ flex: 1, justifyContent: 'center' }}>   {/* the selected maid's name in the banner (owner 11-29) */}
        <Text numberOfLines={1} style={{ textAlign: 'center', fontSize: 15, fontWeight: '800', color: '#3a2a1a' }}>{name(m)}</Text></View> : null;
      case 'hud_coin': case 'hud_gem':                                 // top bar: gold (from the slot), gems (hard currency)
        return <View style={{ flex: 1, justifyContent: 'center' }}><Text adjustsFontSizeToFit numberOfLines={1} style={{ textAlign: 'right', textAlignVertical: 'center', color: '#fff', fontSize: 13, fontWeight: '800' }}>{d ? d.balances[b.id === 'hud_coin' ? 'coin' : 'gem'].toLocaleString() : ''}</Text></View>;
      case 'mail': return <Pressable onPress={() => setInbox(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{has('envelope') ? null : <Text style={{ fontSize: 20 }}>✉</Text>}</Pressable>;   // owner 12-04: the inbox (no 即將推出)
      case 'close': return <Pressable onPress={home} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>   {/* its picture is the button */}
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : <Text style={{ color: '#fff', fontSize: 20, fontWeight: '900' }}>×</Text>}</Pressable>;                                // its picture is drawn; tapping is the box below
      case 'go': return <Pressable disabled={short && !noAtk} onPress={goFight} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', borderRadius: 999, backgroundColor: short && !has('go_button_off') ? 'rgba(90,90,90,0.85)' : 'transparent' }}>   {/* grey: not enough coins */}
        <Outlined size={30} style={{ transform: [{ translateY: 4 }] }} font={s.styles?.fonts?.button} fill={short ? '#e6e6e6' : '#fff9d2'} stroke="#321404" width={2.5} drop="#210d02">{s.texts.go}</Outlined></Pressable>;   {/* outlined like the gold: readable on the grey button */}
      case 'back': return <Pressable onPress={home} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{has('back_button') ? null : <Text style={{ color: '#fff', fontSize: 24, fontWeight: '900' }}>←</Text>}</Pressable>;   {/* arrow only (owner 11-29) */}
      case 'members': return (                                         // carousel: every maid, tap one to put her on the card
        <ScrollView ref={strip} horizontal showsHorizontalScrollIndicator={false} contentContainerStyle={{ alignItems: 'center', gap: 8, paddingHorizontal: 4 }}>
          {(d?.maids ?? []).map((x, i) => (
            <Pressable key={x.id} onPress={() => setPick(i)} onLayout={i === 1 ? (e) => setItemW(e.nativeEvent.layout.x) : undefined} style={{ height: '100%', aspectRatio: 0.82 }}>
              <View style={{ flex: 1, overflow: 'hidden', borderRadius: 6, borderWidth: i === pick ? 3 : 1.5, borderColor: i === pick ? '#e3c26a' : '#8a7a5a', backgroundColor: '#3a3a44' }}>
                <Image source={{ uri: assetUrl(`${x.image}/crop?part=head&size=512`)! }} resizeMode="cover" style={{ width: '100%', height: '100%' }} />   {/* head and shoulders, cut to her (owner 12-02) */}
              </View>
              {(i === pick ? slots.on : slots.off) && <Image source={{ uri: assetUrl((i === pick ? slots.on : slots.off)!)! }} resizeMode="stretch" style={{ position: 'absolute', inset: 0 }} />}
              <View style={{ position: 'absolute', bottom: 3, left: '8%', right: '8%', borderRadius: 4, backgroundColor: '#8b1a1a', borderWidth: 1, borderColor: '#e3c26a' }}><Text numberOfLines={1} style={{ textAlign: 'center', color: '#fff9d2', fontSize: 11, lineHeight: 15, fontWeight: '800' }}>{name(x)}</Text></View>   {/* name on a deep red, gold-edged plate (owner 11-29: not black) */}
            </Pressable>))}
        </ScrollView>);
      default: return undefined;
    }
  };
  return (
    <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 100 }} pointerEvents="box-none">   {/* over the slot: its coins / gems / menu stay visible */}
      {(dim.dim > 0 || dim.blur > 0) && <View pointerEvents="none" style={dimStyle(dim)} />}   {/* darker behind 出擊準備 (overlay_rules.dim) */}
      <ScreenView code="sortie" transparent top renderBox={renderBox}
        overlay={<>
          {store && <Store onClose={() => setStore(false)} />}
          {inbox && <Inbox onClose={() => setInbox(false)} />}
          {msg ? <Pressable onPress={() => setMsg('')} style={{ position: 'absolute', left: '15%', right: '15%', top: '45%', zIndex: 30, padding: 14, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.8)' }}><Text style={{ color: '#fff', textAlign: 'center', fontSize: 16 }}>{msg}</Text></Pressable> : null}
        </>} />
      {pop && !store && <AttackPop pop={pop} s={scr.current} dim={dim} onCancel={() => setPop(null)} onGold={() => setStore(true)} onAttack={attackGo} />}{/* whole screen, as Battle */}
      {fight && <Battle maid={fight} target={target} raid={raid} onClose={() => { setFight(null); onClose(); }} />}   {/* full screen, not inside the card's stage; 先避開: back to the slot */}
    </View>
  );
}

// owner 12-05: the Attack pop-up. The foe's round picture, nickname, the payout (large), the fee; short of coins: [+] gold
// (the shop, to buy gems) and Attack! greyed. Tap outside: back to the Attack screen (nothing paid).
function AttackPop({ pop, s, dim, onCancel, onGold, onAttack }: { pop: Pop; s: Screen | null; dim: { dim: number; blur: number };
                     onCancel: () => void; onGold: () => void; onAttack: () => void }) {
  const t = (k: string) => s?.texts[k] ?? '';
  const f = s?.styles?.fonts ?? {};
  return <Pressable onPress={onCancel} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 150, alignItems: 'center', justifyContent: 'center' }}>
    <View pointerEvents="none" style={dimStyle(dim)} />{/* the same darkening as every pop-up (overlay_rules) */}
    <Pressable onPress={() => {}} style={{ width: '78%', alignItems: 'center', gap: 10, paddingVertical: 18, paddingHorizontal: 14, borderRadius: 14,
      backgroundColor: '#fbf6ea', borderColor: '#8b1a1a', borderWidth: 4 }}>
      <View style={{ height: 84 }}><Avatar name={pop.foe.nickname} picture={pop.foe.picture} style={(s?.styles as { avatar?: AvatarStyle } | undefined)?.avatar} /></View>
      <Text numberOfLines={1} style={{ fontSize: 18, fontWeight: '800', color: '#3a2a1a' }}>{pop.foe.nickname ?? ''}</Text>
      <Text style={{ fontSize: 14, color: '#6b5a40' }}>{t('pop_payout')}</Text>
      <Outlined size={34} font={f.number} fill="#ffd34d" stroke="#321404" width={2.5} drop="#210d02">{`$${pop.payout.toLocaleString('en-US')}`}</Outlined>
      <Text style={{ fontSize: 16, color: pop.short ? '#c0392b' : '#3a2a1a', fontWeight: '700' }}>{`${t('pop_fee')} $${pop.fee.toLocaleString('en-US')}`}</Text>
      {pop.short && <Pressable onPress={onGold} style={{ flexDirection: 'row', alignItems: 'center', gap: 6, paddingVertical: 4, paddingHorizontal: 12, borderRadius: 999,
        backgroundColor: '#3a2a1a', borderWidth: 1.5, borderColor: '#c9a227' }}>
        <Text style={{ color: '#ffd36a', fontSize: 18, fontWeight: '900' }}>＋</Text><Text style={{ color: '#fff9d2', fontSize: 15, fontWeight: '800' }}>{t('pop_gold')}</Text></Pressable>}
      <Pressable disabled={pop.short} onPress={onAttack} style={{ marginTop: 4, alignSelf: 'stretch', paddingVertical: 10, borderRadius: 999, alignItems: 'center',
        backgroundColor: pop.short ? 'rgba(90,90,90,0.85)' : '#9f1d1d', borderColor: '#e3c26a', borderWidth: 2 }}>
        <Outlined size={26} font={f.button} fill={pop.short ? '#e6e6e6' : '#fff9d2'} stroke="#321404" width={2.5} drop="#210d02">{t('pop_attack')}</Outlined></Pressable>
    </Pressable>
  </Pressable>;
}

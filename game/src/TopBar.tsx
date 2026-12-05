// The top bar on every screen (owner 11-30: "always keep gold, gem, envelope and menu there"; one module for all):
// the coin and gem bars with their +, the envelope (red dot: a letter waits) and ☰. Drawn from the "home" screen's
// own boxes (positions and pictures set on the admin site), so one change there reaches every screen. Mounted once in
// app/_layout.tsx above all pages and overlays. Numbers: GET /player/slot (coins) and /player/sortie (gems);
// hud.coins(n) / hud.refresh() let a page update them (the slot rolls its coins up, a sortie spends them).
import { useEffect, useRef, useState } from 'react';
import { createElement, } from 'react';
import { Animated, Easing, Image, Platform, Pressable, Text, View } from 'react-native';
import { SafeAreaView, useSafeAreaInsets } from 'react-native-safe-area-context';
import { useFonts, TitanOne_400Regular } from '@expo-google-fonts/titan-one';
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { MenuPanel } from './Menu';
import Inbox from './Inbox';                                         // the envelope's inbox (owner 12-04)
import { listen } from './live';                                 // 即時推播: a raid took my coins (owner 12-02)
import Store from './Store';
import Sortie from './Sortie';
import Battle from './Battle';

const IDS = new Set(['hud_bar_coin', 'hud_coin_icon', 'coins', 'coin_plus', 'hud_bar_gem', 'hud_gem_icon', 'gem', 'gem_plus', 'envelope', 'menu',
                     'hud_attacks', 'hud_capsules', 'hud_raids', 'hud_shields']);   // owner 12-04: + shields (talisman)   // the home boxes that make the bar (owner 12-01: + attacks available, mystery eggs)
const EGG = '🥚';
const FLY = 36;                                                      // a flying icon's size (px) at the start                                                    // until the mystery-egg picture exists (Meshy sheet)
const fmt = (n: number) => n.toLocaleString('en-US');
type Kind = 'coin' | 'attack' | 'egg' | 'raid';                               // what flies to the bar (owner 12-01)
type FlyReq = { kind: Kind; from: { x: number; y: number }; pieces: number; total: number; delay: number };   // total: the new count shown on arrival
type Listener = { coins?: (n: number) => void; refresh?: () => void; height?: (px: number) => void; fly?: (r: FlyReq) => void };
const listeners = new Set<Listener>();
let barPx = 0;                                                       // the bar's height on this screen (px, safe area included)
export const hud = {                                                  // pages talk to the bar through these
  coins: (n: number) => listeners.forEach((l) => l.coins?.(n)),       // show this coin count now (the slot's roll-up)
  refresh: () => listeners.forEach((l) => l.refresh?.()),             // read the balances again (after a spend)
  fly: (r: FlyReq) => listeners.forEach((l) => l.fly?.(r)),           // owner 12-01: icons fly from `from` (screen px) to their counter
};

function Flyer({ icon, from, to, ms, delay, onArrive }: { icon: string | null; from: { x: number; y: number }; to: { x: number; y: number }; ms: number; delay: number; onArrive: () => void }) {
  const t = useRef(new Animated.Value(0)).current;                   // 0 at the reels, 1 at the counter
  useEffect(() => { Animated.timing(t, { toValue: 1, duration: ms, delay, easing: Easing.inOut(Easing.quad), useNativeDriver: false }).start(onArrive); }, []);
  const cx = (from.x + to.x) / 2, cy = Math.min(from.y, to.y) - 80;  // an arc that rises over both ends
  const path = (a: number, c: number, b: number) => t.interpolate({ inputRange: [0, 0.25, 0.5, 0.75, 1],
    outputRange: [0, 0.25, 0.5, 0.75, 1].map((u) => (1 - u) * (1 - u) * a + 2 * (1 - u) * u * c + u * u * b) });   // quadratic Bézier
  return <Animated.View pointerEvents="none" style={{ position: 'absolute', left: -FLY / 2, top: -FLY / 2, width: FLY, height: FLY,
      transform: [{ translateX: path(from.x, cx, to.x) }, { translateY: path(from.y, cy, to.y) }, { scale: t.interpolate({ inputRange: [0, 1], outputRange: [1, 0.6] }) }],
      opacity: t.interpolate({ inputRange: [0, 0.85, 1], outputRange: [1, 1, 0] }) }}>
    {icon ? <Image source={{ uri: assetUrl(icon)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : <Text style={{ fontSize: FLY * 0.8 }}>{EGG}</Text>}
  </Animated.View>;
}

export function useTopBarHeight(): number {                          // owner 11-30: pages start right under the bar, sized by the screen
  const [h, setH] = useState(barPx);
  useEffect(() => { const l: Listener = { height: setH }; listeners.add(l); return () => { listeners.delete(l); }; }, []);
  return h;
}

export default function TopBar() {
  const [fonts] = useFonts({ TitanOne_400Regular });
  const [coins, setCoins] = useState<number | null>(null);
  const [gems, setGems] = useState<number | null>(null);
  const [attacks, setAttacks] = useState<number | null>(null);       // attacks available (balances.sortie: the slot's three swords)
  const [eggs, setEggs] = useState<number | null>(null);
  const [shields, setShields] = useState<number | null>(null);       // shields held (balances.talisman, owner 12-04)
  const [unread, setUnread] = useState(0);                           // letters never opened (owner 12-05: 0 = envelope without the red dot)
  const [pollS, setPollS] = useState<number | null>(null);           // ask the server again every … s (letter_rules.poll_seconds, owner 12-05: 30)
  const [raids, setRaids] = useState<number | null>(null);           // raids stored (balances.raid: the slot's three keys, owner 12-01)             // mystery eggs held (balances.capsule until the inventory proposal)
  const [msg, setMsg] = useState('');
  const [fight, setFight] = useState<{ starts_at: number; ends_at: number } | null>(null);   // owner 12-01: a sortie on the clock (⚔ ring)
  const [raidRun, setRaidRun] = useState<{ starts_at: number; ends_at: number } | null>(null);   // owner 12-02: a raid on the clock (🗝 ring); no screen
  const [tick, setTick] = useState(Date.now());
  useEffect(() => {                                                  // every 5 s: is a fight running? (one at a time)
    type Cur = { battle: { starts_at: number; ends_at: number; result: unknown } | null };
    const clock = (x: Cur) => (x.battle && !x.battle.result ? { starts_at: x.battle.starts_at, ends_at: x.battle.ends_at } : null);
    const poll = () => {                                             // sorties and raids apart (owner 12-02); reading a raid that ended settles it
      playerApi<Cur>('/api/v1/player/battle/current?kind=attack').then((x) => setFight(clock(x))).catch(() => {});
      playerApi<Cur>('/api/v1/player/battle/current?kind=raid').then((x) => setRaidRun((was) => { const now = clock(x); if (was && !now) load(); return now; })).catch(() => {});   // ended: coins + counters again
    };
    poll(); const a = setInterval(poll, 5000), b = setInterval(() => setTick(Date.now()), 1000);
    return () => { clearInterval(a); clearInterval(b); };
  }, []);
  const [battleOpen, setBattleOpen] = useState(false);
  const targets = useRef<Record<string, { x: number; y: number }>>({});   // each counter's centre on screen (px)
  const views = useRef<Record<string, any>>({});   // eslint-disable-line @typescript-eslint/no-explicit-any
  const [flyers, setFlyers] = useState<{ id: number; kind: Kind; icon: string | null; from: { x: number; y: number }; to: { x: number; y: number }; delay: number; first: boolean; total: number }[]>([]);
  const [bump, setBump] = useState<Record<string, Animated.Value>>({ coin: new Animated.Value(1), attack: new Animated.Value(1), egg: new Animated.Value(1), raid: new Animated.Value(1), shield: new Animated.Value(1) });
  const seq = useRef(0);
  const homeRef = useRef<Screen | null>(null);                       // the latest home screen, for the fly listener (set once at mount)
  const roll = (set: (n: number) => void, from: number, to: number) => {   // the number counts up over 0.8 s
    const t0 = Date.now(); const id = setInterval(() => { const p = Math.min(1, (Date.now() - t0) / 800); set(Math.floor(from + (to - from) * p)); if (p >= 1) clearInterval(id); }, 30);
  };
  const arrive = (kind: Kind, total: number) => {                    // the first piece lands: the counter pops and counts up
    Animated.sequence([Animated.timing(bump[kind], { toValue: 1.2, duration: 150, useNativeDriver: false }), Animated.timing(bump[kind], { toValue: 1, duration: 150, useNativeDriver: false })]).start();
    if (kind === 'coin') setCoins((c) => { roll(setCoins, c ?? 0, total); return c; });
    if (kind === 'attack') setAttacks((c) => { roll(setAttacks, c ?? 0, total); return c; });
    if (kind === 'egg') setEggs((c) => { roll(setEggs, c ?? 0, total); return c; });
    if (kind === 'raid') setRaids((c) => { roll(setRaids, c ?? 0, total); return c; });
  };
  const [open, setOpen] = useState<'letter' | 'menu' | 'store' | 'sortie' | 'raid' | null>(null);   // raid: 出擊準備 in 搜寶 mode (owner 12-02: like a sortie)
  const [home, setHome] = useState<Screen | null>(null);              // the home screen (for the menu's texts and the dot)
  const insets = useSafeAreaInsets();
  const [stageW, setStageW] = useState(0);                           // the 9:16 stage width the bar is drawn on
  useEffect(() => {                                                  // its height: the lowest bar box (home layout) on this screen
    if (!home || !stageW) return;
    const bottom = Math.max(0, ...home.boxes.filter((b) => IDS.has(b.id)).map((b) => b.y + b.h));   // % of the stage
    const px = Math.ceil(insets.top + (bottom / 100) * (stageW * 16) / 9);
    if (px !== barPx) { barPx = px; listeners.forEach((l) => l.height?.(px)); }
  }, [home, stageW, insets.top]);
  const letters = () => playerApi<{ unread: number; poll_s?: number | null }>('/api/v1/player/letters')
    .then((x) => { setUnread(x.unread); setPollS(x.poll_s ?? null); }).catch(() => {});   // unread count + how often to ask
  useEffect(() => { if (!pollS) return; const t = setInterval(letters, pollS * 1000); return () => clearInterval(t); }, [pollS]);   // owner 12-05: check the server every 30 s
  const load = () => {
    playerApi<{ balances: { coin: number; sortie?: number; capsule?: number; raid?: number; talisman?: number } }>('/api/v1/player/slot')
      .then((x) => { setCoins(x.balances.coin); setAttacks(x.balances.sortie ?? 0); setEggs(x.balances.capsule ?? 0); setRaids((x.balances as { raid?: number }).raid ?? 0); setShields(x.balances.talisman ?? 0); }).catch(() => {});
    playerApi<{ balances?: { gem: number } }>('/api/v1/player/sortie').then((x) => setGems(x.balances?.gem ?? 0)).catch(() => {});
    letters();                                                       // the envelope's red dot
  };
  useEffect(() => {
    load();
    const l: Listener = { coins: setCoins, refresh: load, fly: (r) => {
      const to = targets.current[r.kind]; if (!to) { arrive(r.kind, r.total); return; }   // no counter on screen: just update
      const h = homeRef.current;                                     // not `home`: this listener was made before the screen loaded
      const icon = r.kind === 'coin' ? h?.boxes.find((b) => b.id === 'hud_coin_icon')?.image ?? null
        : h?.boxes.find((b) => b.id === (r.kind === 'attack' ? 'symbol_sword' : r.kind === 'raid' ? 'symbol_key' : 'hud_egg_icon'))?.image ?? null;   // owner 12-02: the slot's sword flies (as the key)
      const f = (h?.styles as { fly?: { stagger_ms?: number } } | undefined)?.fly;
      const add = Array.from({ length: Math.max(1, r.pieces) }, (_, i) => ({ id: ++seq.current, kind: r.kind, icon, from: r.from, to, total: r.total,
        delay: r.delay + i * (f?.stagger_ms ?? 60), first: i === 0 }));
      setFlyers((x) => [...x, ...add]);
    } };
    listeners.add(l);
    const stop = listen('coins', load);                             // owner 12-02: robbed — the coins drop on the bar
    return () => { listeners.delete(l); stop(); };
  }, []);
  const num = (n: number | null) => (n == null ? null : (
    <View style={{ flex: 1, alignItems: 'flex-end', justifyContent: 'center', paddingRight: 4 }}>
      <Outlined size={15} font={fonts ? 'TitanOne_400Regular' : undefined} fill="#fff9d2" stroke="#321404" width={1.5} drop="#210d02">{fmt(n)}</Outlined></View>));
  const pic = (u: string | null | undefined, onPress: () => void) => (
    <Pressable onPress={onPress} style={{ flex: 1 }}>{u ? <Image source={{ uri: assetUrl(u)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</Pressable>);
  const mark = (k: string) => (r: unknown) => { views.current[k] = r; };   // where a counter is, for the flying icons
  const measure = (k: string) => () => views.current[k]?.measureInWindow((x: number, y: number, w: number, h: number) => { targets.current[k] = { x: x + w / 2, y: y + h / 2 }; });
  const chip = (k: 'attack' | 'egg' | 'raid' | 'shield', b: ScreenBox, s: Screen, n: number | null, onPress?: () => void) => {   // ⚔ / 🥚: symbol + count badge
    const icon = s.boxes.find((x) => x.id === (k === 'attack' ? 'hud_attack_icon' : k === 'raid' ? 'symbol_key' : k === 'shield' ? 'symbol_talisman' : 'hud_egg_icon'))?.image;   // shield: the slot's talisman (as raid uses symbol_key, owner 12-04)   // raid: the slot's key
    const outline = (s.styles as { outlines?: Record<string, string> } | undefined)?.outlines ?? {};   // per counter outline colour (admin)   // owner 12-01: Meshy medallion / mystery egg, same style as the coin and gem
    return <Pressable disabled={!onPress} onPress={onPress} style={{ flex: 1 }}>   {/* owner 12-01: a symbol with a count badge, small; always fully visible (none left: grey badge) */}
      <Animated.View ref={mark(k) as never} onLayout={measure(k)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', transform: [{ scale: bump[k] }] }}>
        {icon ? <Image source={{ uri: assetUrl(icon)! }} resizeMode="contain" style={[{ width: '100%', height: '100%' }, outline[k] ? ({ filter: `drop-shadow(0 0 1.5px ${outline[k]}) drop-shadow(0 0 1.5px ${outline[k]}) drop-shadow(0 1px 2px rgba(0,0,0,0.6))` } as object) : null]} />   /* owner 12-01: a thick dark outline so a pale icon stands out on the sky */
               : <Text style={{ fontSize: 24 }}>{EGG}</Text>}</Animated.View>
      {(k === 'attack' ? fight : k === 'raid' ? raidRun : null) && Platform.OS === 'web' && createElement('div', { style: {   // the countdown ring: the part still to go, around the medallion (⚔ sortie, 🗝 raid)
        position: 'absolute', inset: -3, borderRadius: '50%', pointerEvents: 'none',
        background: `conic-gradient(${(s.styles as { badges?: Record<string, string> } | undefined)?.badges?.attack ?? '#d62828'} ${((c) => Math.max(0, Math.min(1, (c.ends_at - tick) / Math.max(1, c.ends_at - c.starts_at))))((k === 'attack' ? fight : raidRun)!) * 360}deg, transparent 0)`,
        WebkitMask: 'radial-gradient(farthest-side, transparent calc(100% - 4px), #000 calc(100% - 4px))', mask: 'radial-gradient(farthest-side, transparent calc(100% - 4px), #000 calc(100% - 4px))' } })}
      {n != null && <View style={{ position: 'absolute', top: -4, right: -6, minWidth: 18, height: 18, paddingHorizontal: 4, borderRadius: 9, backgroundColor: n ? ((s.styles as { badges?: Record<string, string> } | undefined)?.badges?.[k] ?? '#d62828') : '#6b6b6b', borderWidth: 1.5, borderColor: '#fff', alignItems: 'center', justifyContent: 'center' }}>
        <Outlined size={11} font={fonts ? 'TitanOne_400Regular' : undefined} fill="#ffffff" stroke="#1a1a1a" width={1}>{fmt(n)}</Outlined></View>}
    </Pressable>;
  };
  const box = (b: ScreenBox, s: Screen) => {
    if (home !== s) setTimeout(() => setHome(s), 0);
    homeRef.current = s;
    if (!IDS.has(b.id)) return null;                                  // everything else belongs to the slot page
    switch (b.id) {
      case 'coins': return num(coins);
      case 'hud_coin_icon': return <Animated.View ref={mark('coin') as never} onLayout={measure('coin')} style={{ flex: 1, transform: [{ scale: bump.coin }] }}>
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</Animated.View>;   // coins fly here
      case 'hud_attacks': return chip('attack', b, s, attacks, fight ? () => setBattleOpen(true) : attacks ? () => setOpen('sortie') : undefined);   // tap: the running fight, else 出擊準備
      case 'hud_shields': return chip('shield', b, s, shields);   // owner 12-04: shown only; no screen
      case 'hud_raids': return chip('raid', b, s, raids, raidRun ? undefined : raids ? () => setOpen('raid') : undefined);   // owner 12-02: a running raid has no screen (its ring counts down)   // tap: pick a maid, Go!; the game picks the victim (owner 12-02)
      case 'hud_capsules': return chip('egg', b, s, eggs);   // owner 12-04: no 即將推出 pop-up; tap: the gacha screen (not built yet)
      case 'gem': return num(gems);
      case 'coin_plus': case 'gem_plus': return pic(b.image, () => setOpen('store'));   // the gold ＋: the store
      case 'menu': return pic(b.image, () => setOpen('menu'));        // ☰ -> the tabs
      case 'envelope': return pic((unread > 0 ? s.boxes.find((x) => x.id === 'envelope_dot')?.image : null) ?? b.image,
        () => { if (open === 'letter') { setOpen(null); load(); } else setOpen('letter'); });   // red dot: an unread letter waits; all read: the plain envelope (owner 12-05)   // owner 12-05: tap again = close the inbox / letter
      default: return undefined;                                      // bars and icons: their pictures
    }
  };
  return <>
    <SafeAreaView edges={['top']} pointerEvents="box-none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 500 }}
                  onLayout={(e) => { const { width, height } = e.nativeEvent.layout; setStageW(Math.min(width, ((height - insets.top) * 9) / 16)); }}>
      <ScreenView code="home" transparent top renderBox={box} />      {/* the slot's own bar boxes, at the top of the screen */}
    </SafeAreaView>
    {/* what the bar opens sits under it (zIndex 400 < 500): the bar stays on top everywhere */}
    {open === 'letter' && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400 }}><Inbox onClose={() => { setOpen(null); load(); }} /></View>}
    {open === 'menu' && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400 }}><MenuPanel dot={home?.boxes.find((x) => x.id === 'envelope_dot')?.image} texts={home?.texts} onClose={() => setOpen(null)} /></View>}
    {(open === 'sortie' || open === 'raid') && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400 }}><Sortie raid={open === 'raid'} onClose={() => { setOpen(null); load(); }} /></View>}
    {battleOpen && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400 }}><Battle maid="" onClose={() => { setBattleOpen(false); load(); }} /></View>}
    {msg ? <Pressable onPress={() => setMsg('')} style={{ position: 'absolute', left: '15%', right: '15%', top: '45%', zIndex: 600, padding: 14, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.8)' }}><Text style={{ color: '#fff', textAlign: 'center', fontSize: 16 }}>{msg}</Text></Pressable> : null}
    <View pointerEvents="none" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 550 }}>   {/* the flying icons, over everything, never in the way of a tap */}
      {flyers.map((f) => <Flyer key={f.id} icon={f.icon} from={f.from} to={f.to} delay={f.delay}
        ms={(home?.styles as { fly?: { ms?: number } } | undefined)?.fly?.ms ?? 700}
        onArrive={() => { if (f.first) arrive(f.kind, f.total); setFlyers((x) => x.filter((y) => y.id !== f.id)); }} />)}
    </View>
    {open === 'store' && <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400 }}><Store onClose={() => { setOpen(null); load(); }} /></View>}
  </>;
}

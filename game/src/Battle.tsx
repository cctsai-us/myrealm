// 對戰中 (owner 11-30): my maid left vs the foe right, a clock in the middle (hand + ring follow the time left; the speed-up
// emblem on it pays gems to finish now), two panels with all four stats (only stamina falls over time), ← back. No words.
// Data: GET /api/v1/player/battle (demo until battle rules exist). Layout, texts, fonts: the "battle" screen (admin).
// Frames are the screen's picture slots; until one is picked a plain stand-in is drawn so the layout reads.
import { useEffect, useRef, useState } from 'react';
import { Animated, Image, Pressable, Text, View } from 'react-native';
import { useFonts } from 'expo-font';
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import { hud, useTopBarHeight } from './TopBar';

type T4 = Record<string, string | null | undefined>;
type St = { value: number | null; max: number; level?: number; start?: number; end?: number };
type Side = { kind: 'maid' | 'rift'; name: T4; image: string | null; pose?: string | null; level?: number; stats: Record<string, St> };   // pose: her fight picture (owner 11-30)
type Reward = { coin: number; gem: number; egg: number };
type Bundle = { tier: string; kind: 'coin' | 'gem' | 'egg'; amount: number };
type Result = { won: boolean; rewards: Reward; bundles: Bundle[]; pick: number; opened: number[] };
type Data = { id: string; result: Result | null; me: Side; foe: Side; prefer: string | null; place?: { era: T4; site: T4; event: T4 }; starts_at: number; full_ms: number; ends_at: number;
              rounds_max: number; timeline: number[][]; skip_gems_per_min: number; background: string | null; demo: boolean };
const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const COLOR: Record<string, string> = { strength: '#c0392b', intelligence: '#2f6fb5', endurance: '#2e8b57', stamina: '#d08a1e' };   // same as 出擊準備
const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || x.zh || '' : '');   // one language of a 4-language text (old DB rows: zh only)
// A frame picture made taller without bending its corners (owner 11-30): the top and bottom caps keep the picture's own
// proportions (read from the picture itself); only the plain middle band stretches. cap = share of its height per cap.
function Sliced({ uri, cap = 0.42, onFull }: { uri: string; cap?: number; onFull?: (px: number) => void }) {   // onFull: the picture's height at this width
  const [w, setW] = useState(0);
  const [mid, setMid] = useState(0);
  const [aspect, setAspect] = useState(0);                            // the picture's width / height
  useEffect(() => { Image.getSize(uri, (iw, ih) => setAspect(iw / ih), () => {}); }, [uri]);
  const full = aspect ? w / aspect : 0;                                // the picture's height at this width
  useEffect(() => { if (full) onFull?.(full); }, [full]);
  const c = full * cap;                                               // one cap's height
  const img = (top: number, h: number) => <Image source={{ uri }} resizeMode="stretch" style={{ position: 'absolute', left: 0, width: w, top, height: h }} />;
  return <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }} onLayout={(e) => setW(e.nativeEvent.layout.width)}>
    {w > 0 && aspect > 0 && <>
      <View style={{ height: c, overflow: 'hidden' }}>{img(0, full)}</View>                                  {/* top cap */}
      <View style={{ flex: 1, overflow: 'hidden' }} onLayout={(e) => setMid(e.nativeEvent.layout.height)}>
        {mid > 0 && img(-mid * cap / (1 - 2 * cap), mid / (1 - 2 * cap))}</View>                        {/* the middle band, stretched */}
      <View style={{ height: c, overflow: 'hidden' }}>{img(c - full, full)}</View>                           {/* bottom cap */}
    </>}
  </View>;
}

const STANDIN: Record<string, object> = {                            // until a frame picture is picked (admin)
  me_panel: { backgroundColor: 'rgba(16,48,34,0.9)', borderColor: '#d6b25e', borderWidth: 2, borderRadius: 10 },
  foe_panel: { backgroundColor: 'rgba(70,16,20,0.9)', borderColor: '#d6b25e', borderWidth: 2, borderRadius: 10 },
};

export default function Battle({ maid, target, onClose }: { maid: string; target?: { era: string; event: string }; onClose: () => void }) {
  useFonts({ AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf'), LuckiestGuy: require('../assets/fonts/LuckiestGuy.ttf') });
  const [d, setD] = useState<Data | null>(null);
  const barH = useTopBarHeight();                                    // the shared top bar's height on this phone
  const [err, setErr] = useState('');
  const [now, setNow] = useState(Date.now());                        // the countdown ticks
  const [ended, setEnded] = useState(false);                         // the clock reached the end: read the fight again (result + rewards credited)
  const load = () => playerApi<{ battle: Data | null }>('/api/v1/player/battle/current')   // owner 12-01: the server's fight (decided on Go!)
    .then((x) => { if (x.battle) setD(x.battle); else onClose(); }).catch((e) => setErr((e as Error).message));
  useEffect(() => { load(); const t = setInterval(() => setNow(Date.now()), 250); return () => clearInterval(t); }, []);
  useEffect(() => { if (d && !d.result && now >= d.ends_at && !ended) { setEnded(true); load(); hud.refresh(); } }, [now, d]);
  const clock = d ? Math.max(0, Math.min(now, d.ends_at) - d.starts_at) : 0;   // ms on the clock; it stops at ends_at (someone fell early)
  const done = d ? Math.min(1, clock / Math.max(1, d.full_ms)) : 0;  // the hand: one turn = the whole clock
  const roundNow = d ? (clock / Math.max(1, d.full_ms)) * d.rounds_max : 0;   // where the fight is in its timeline
  const stam = (side: 1 | 2) => {                                    // the stamina bar: straight between the two rounds around now
    const tl = d!.timeline; const i = Math.min(tl.length - 1, Math.floor(roundNow)); const j = Math.min(tl.length - 1, i + 1);
    return tl[i][side] + (tl[j][side] - tl[i][side]) * Math.min(1, roundNow - i);
  };
  const price = d ? Math.ceil(Math.max(0, d.ends_at - now) / 60_000) * d.skip_gems_per_min : 0;   // gems to finish now
  const over = !!d?.result;                                          // owner 12-01: the result, on this same screen
  const opened = d?.result?.opened ?? [];                            // bundles the player opened (server)
  const openBundle = (i: number) => playerApi<Data>(`/api/v1/player/battle/${d!.id}/open`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ i }) })
    .then((x) => { setD(x); hud.refresh(); }).catch((e) => setMsg((e as Error).message));
  const skipNow = () => playerApi<Data>(`/api/v1/player/battle/${d!.id}/skip`, { method: 'POST' })   // the speed-up emblem: pay gems, the result now
    .then((x) => { setD(x); hud.refresh(); }).catch((e) => setMsg((e as Error).message));
  const show = useRef(new Animated.Value(0)).current;                // 0 -> 1 over the result's first 2 s
  const [prog, setProg] = useState(0);                               // the same 0 -> 1, for the counting numbers
  useEffect(() => { if (!over) return; const id = show.addListener(({ value }) => setProg(value)); Animated.timing(show, { toValue: 1, duration: 2000, useNativeDriver: false }).start(); return () => show.removeListener(id); }, [over]);
  const step = (a: number, b: number) => show.interpolate({ inputRange: [0, a, b, 1], outputRange: [0, 0, 1, 1] });   // a part's own window
  const winner = over ? (d!.result!.won ? 'me' : 'foe') : null;
  const [msg, setMsg] = useState('');
  const [blur, setBlur] = useState(0);                               // the scene's blur (screen style bg_blur)
  const [dim, setDim] = useState(0);
  const [frameH, setFrameH] = useState(0);                           // the panel picture's own height (px) at the panel's width                                 // the scene's darkening 0-1 (screen style bg_dim)
  const value = (k: string, v: St, mine: boolean) => k === 'stamina' && d ? Math.round(stam(mine ? 1 : 2)) : v.value;   // only stamina moves, as the server's fight moves

  const panel = (side: Side, s: Screen, mine: boolean, frame?: string | null) => {   // round head + name, then the four stats
    return <View style={{ flex: 1 }}>
      {frame ? <Sliced uri={assetUrl(frame)!} onFull={setFrameH} /> : <View style={[{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }, STANDIN[mine ? 'me_panel' : 'foe_panel']]} />}
      {(() => {
        const line = frameH * ((s.styles as { panel_line?: number } | undefined)?.panel_line ?? 0.3);   // the frame's gold line (share of its height, screen style)
        const edge = frameH * ((s.styles as { panel_top?: number } | undefined)?.panel_top ?? 0.045);   // the frame's top border, inner edge
        const head = Math.max(14, (line - edge) * 0.72);              // owner 11-30: the head clear of the top border and of the gold line
        return <>
      <View style={{ position: 'absolute', top: edge, left: '22%', right: '22%', height: line - edge, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 6 }}>   {/* owner 11-30: head + name centred between the corner flowers, never on them */}
        <View style={{ width: head, height: head, borderRadius: 999, overflow: 'hidden', borderWidth: 2, borderColor: '#d6b25e', backgroundColor: '#222' }}>
          {side.image ? <Image source={{ uri: assetUrl(side.image)! }} resizeMode="cover" style={{ width: '100%', height: '300%' }} /> : null}</View>
        <Text numberOfLines={1} style={{ flexShrink: 1, color: '#fff3d6', fontSize: 14, fontFamily: s.styles?.fonts?.title }}>
          {tx(side.name)}{side.kind === 'rift' && side.level ? ` ${s.texts.level ?? ''}${side.level}` : ''}</Text>
      </View>
      <View style={{ flex: 1, paddingLeft: '12%', paddingRight: '10%', paddingTop: line + 2, paddingBottom: frameH * ((s.styles as { panel_bottom?: number } | undefined)?.panel_bottom ?? 0.23) }}>   {/* owner 11-30: the stats between the gold line and the bottom waves, clear of the corner patterns */}
      <View style={{ flex: 1, justifyContent: 'center', gap: 3 }}>   {/* owner 11-30: the four rows close together */}
      {STATS.filter((k) => side.stats[k]).map((k) => { const v = side.stats[k]; const n = value(k, v, mine); const pct = n != null && v.max ? Math.min(1, n / v.max) : 0;
        return <View key={k} style={[{ flexDirection: 'row', alignItems: 'center', gap: 5, borderRadius: 6, paddingHorizontal: 2 },
          d?.prefer === k ? { borderWidth: 1.5, borderColor: '#ffe27a', backgroundColor: 'rgba(255,226,122,0.12)' } : null]}>   {/* owner 12-01: the scene's preferred stat glows */}
          <Text style={{ color: '#fff3d6', fontSize: 14, width: 34 }}>{s.texts[k] ?? ''}</Text>
          {v.level != null && <View style={{ width: 19, height: 19, borderRadius: 5, backgroundColor: COLOR[k], borderWidth: 1, borderColor: '#3a1a08', alignItems: 'center', justifyContent: 'center' }}>
            <Outlined size={10} font={s.styles?.fonts?.number} fill="#fff" stroke="#2a1205" width={1}>{String(v.level)}</Outlined></View>}
          <View style={{ width: 24, alignItems: 'flex-end' }}><Outlined size={14} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#1a0d04" width={1.2}>{String(n ?? '—')}</Outlined></View>
          <View style={{ flex: 1, height: 11, borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.55)', borderWidth: 1, borderColor: 'rgba(214,178,94,0.7)', overflow: 'hidden' }}>
            <View style={{ width: `${pct * 100}%`, height: '100%', backgroundColor: COLOR[k] }} /></View>
        </View>; })}
      </View>
      </View></>; })()}
    </View>;
  };

  const fighter = (who: 'me' | 'foe', u: string | null | undefined) => {   // result: the winner glows, the loser dims (won / lost poses later: 07)
    const win = winner === who;
    return <View style={{ flex: 1 }}>
      {win && <Animated.View style={{ position: 'absolute', left: 0, right: 0, top: '20%', alignItems: 'center', opacity: step(0.2, 0.5) }}>   {/* a round soft glow behind the winner */}
        <View style={{ width: '62%', aspectRatio: 1, borderRadius: 999, backgroundColor: 'rgba(255,214,90,0.18)', shadowColor: '#ffd65a', shadowOpacity: 0.9, shadowRadius: 60 }} /></Animated.View>}
      {u ? <Image source={{ uri: assetUrl(u)! }} resizeMode="contain" style={[{ width: '100%', height: '100%' }, win ? null : ({ filter: 'grayscale(0.6)', opacity: 0.65 } as object)]} /> : null}
    </View>;
  };
  const fight = (u: string) => <Image source={{ uri: assetUrl(u)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} />;   // cut out (RGBA)
  const box = (b: ScreenBox, s: Screen) => {
    const bb = (s.styles as { bg_blur?: number } | undefined)?.bg_blur ?? 0; if (bb !== blur) setTimeout(() => setBlur(bb), 0);
    const dd = (s.styles as { bg_dim?: number } | undefined)?.bg_dim ?? 0; if (dd !== dim) setTimeout(() => setDim(dd), 0);
    const pic = (side?: Side, flip?: boolean) => side?.image   // fight-pose pictures later (07); the stand picture until then
      ? <View style={[{ flex: 1, mixBlendMode: 'multiply' } as object, flip ? { transform: [{ scaleX: -1 }] } : null]}>   {/* stand pictures have a white ground: multiply drops it until the cut-out fight poses exist (07) */}
          <Image source={{ uri: assetUrl(side.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /></View> : null;
    switch (b.id) {
      case 'background': return null;                                // drawn full screen behind the stage (below)
      case 'me': return over ? fighter('me', d?.me.pose ?? b.image) : d?.me.pose ? fight(d.me.pose) : b.image ? undefined : null;   // owner 11-30: fight pose only; her own, else the screen's stand-in fighter
      case 'foe': return over ? fighter('foe', d?.foe.pose ?? b.image) : d?.foe.pose ? fight(d.foe.pose) : b.image ? undefined : null;
      case 'place_frame': return <View style={{ flex: 1 }}>             {/* owner 11-30: not see-through: solid paper under the plate picture */}
        <View style={{ position: 'absolute', left: '3%', right: '3%', top: '8%', bottom: '8%', borderRadius: 6, backgroundColor: '#f1e2bf' }} />
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="stretch" style={{ width: '100%', height: '100%' }} /> : null}</View>;
      case 'place': return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>   {/* era · site / event (owner 11-30) */}
        <Text numberOfLines={1} style={{ color: '#8b1a1a', fontSize: 17, fontFamily: s.styles?.fonts?.title }}>{[tx(d?.place?.era), tx(d?.place?.site)].filter(Boolean).join('·')}</Text>
        <Text numberOfLines={1} style={{ color: '#3a2a1a', fontSize: 13, fontWeight: '800' }}>{tx(d?.place?.event)}</Text></View>;
      case 'clock': return over ? <Animated.View style={{ flex: 1, opacity: show.interpolate({ inputRange: [0, 0.3, 1], outputRange: [1, 0, 0] }), transform: [{ scale: show.interpolate({ inputRange: [0, 0.3, 1], outputRange: [1, 0.6, 0.6] }) }] }}>   {/* the clock shrinks away */}
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</Animated.View> : undefined;                                // the dial picture (ScreenView)
      case 'clock_ring': if (over) return null; return b.image ? <View style={{ flex: 1, opacity: 0.35 + 0.65 * done }}>   {/* the ring glows brighter as the time runs out */}
        <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /></View> : null;
      case 'clock_hand': if (over) return null; return b.image ? <View style={{ flex: 1, transform: [{ rotate: `${done * 360}deg` }] }}>   {/* one full turn over the battle */}
        <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ position: 'absolute', left: '44%', width: '12%', top: '10%', height: '42%' }} /></View> : null;
      case 'speedup': if (over) return null; return <Pressable onPress={skipNow} style={{ flex: 1 }}>   {/* pay gems: the result now */}
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</Pressable>;
      case 'gem': return null;                                       // drawn inside gem_cost, next to the number
      case 'gem_cost': { const g = s.boxes.find((x) => x.id === 'gem')?.image;   // owner 11-30: gem + price as one, centred under the speed-up
        return d ? <View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 4 }}>
          {g ? <Image source={{ uri: assetUrl(g)! }} resizeMode="contain" style={{ height: '100%', aspectRatio: 1 }} /> : null}
          <Outlined size={16} font={s.styles?.fonts?.number} fill="#e9fff1" stroke="#0c3a22" width={1.5}>{String(price)}</Outlined></View> : null; }
      case 'bundle': case 'bundle_open': case 'reward_coins': case 'reward_egg': return null;   // pictures used inside the result parts
      case 'result_title': return over && !d!.result!.won ? <Animated.View style={{ flex: 1, opacity: step(0.3, 0.45), transform: [{ translateY: step(0.3, 0.6).interpolate({ inputRange: [0, 1], outputRange: [-40, 0] }) }, { scale: step(0.3, 0.6).interpolate({ inputRange: [0, 1], outputRange: [1.3, 1] }) }] }}>
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={[{ width: '100%', height: '100%' }]} /> : null}</Animated.View> : null;   // the retreat plate; a victory shows its plate when the picture exists (Meshy list)
      case 'reward_panel': return over ? <Animated.View style={{ flex: 1, opacity: step(0.55, 0.65) }}>{b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="stretch" style={{ width: '100%', height: '100%' }} /> : null}</Animated.View> : null;
      case 'rewards': { if (!over) return null; const r = d!.result!.rewards; const pic = (id: string) => s.boxes.find((x) => x.id === id)?.image;
        const item = (img: string | null | undefined, n: number) => n > 0 ? <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6 }}>
          {img ? <Image source={{ uri: assetUrl(img)! }} resizeMode="contain" style={{ width: 34, height: 34 }} /> : null}
          <Outlined size={18} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#321404" width={1.5}>{`+${Math.round(n * Math.min(1, Math.max(0, (prog - 0.6) / 0.4))).toLocaleString('en-US')}`}</Outlined></View> : null;
        return <Animated.View style={{ flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'space-evenly', opacity: step(0.6, 0.7) }}>
          {item(pic('reward_coins'), r.coin)}{item(pic('gem'), r.gem)}{item(pic('reward_egg'), r.egg)}</Animated.View>; }
      case 'bundles': { if (!over || !d!.result!.bundles.length) return null; const res = d!.result!; const pic = (id: string) => s.boxes.find((x) => x.id === id)?.image;
        const all = opened.length >= res.pick;                         // after the picks the rest open too (greyed): what was missed
        return <View style={{ flex: 1, flexDirection: 'row', alignItems: 'flex-end', justifyContent: 'space-evenly' }}>
          {res.bundles.map((bu, i) => { const open = opened.includes(i) || all; const missed = all && !opened.includes(i);
            const icon = bu.kind === 'coin' ? pic('reward_coins') : bu.kind === 'gem' ? pic('gem') : pic('reward_egg');
            return <Animated.View key={i} style={{ width: '20%', height: '100%', opacity: step(0.75 + i * 0.05, 0.85 + i * 0.05), transform: [{ scale: step(0.75 + i * 0.05, 0.85 + i * 0.05) }] }}>
              <Pressable disabled={open} onPress={() => openBundle(i)} style={[{ flex: 1 }, missed ? ({ filter: 'grayscale(1)', opacity: 0.55 } as object) : null]}>
                {open && <View style={{ position: 'absolute', top: -26, left: 0, right: 0, flexDirection: 'row', alignItems: 'center', justifyContent: 'center', gap: 2 }}>
                  {icon ? <Image source={{ uri: assetUrl(icon)! }} resizeMode="contain" style={{ width: 20, height: 20 }} /> : null}
                  <Outlined size={13} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#321404" width={1.2}>{`+${bu.amount.toLocaleString('en-US')}`}</Outlined></View>}
                {(open ? pic('bundle_open') : pic('bundle')) ? <Image source={{ uri: assetUrl((open ? pic('bundle_open') : pic('bundle'))!)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}
              </Pressable></Animated.View>; })}
        </View>; }
      case 'me_panel': return d ? panel(d.me, s, true, b.image) : null;
      case 'foe_panel': return d ? panel(d.foe, s, false, b.image) : null;
      case 'back': return <Pressable onPress={onClose} style={{ flex: 1 }}>   {/* ← back to the slot (no words, owner 11-30) */}
        {b.image ? <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : <Text style={{ color: '#fff', fontSize: 28 }}>←</Text>}</Pressable>;
      default: return undefined;
    }
  };

  return <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 400, backgroundColor: '#000' }}>
    {d?.background ? <View style={[{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0 }, blur ? ({ filter: `blur(${blur}px)` } as object) : null]}>   {/* owner 11-30: the scene a little blurred (screen style bg_blur, px) */}
      <Image source={{ uri: assetUrl(d.background)! }} resizeMode="cover" style={{ width: '100%', height: '100%' }} />
      <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: `rgba(0,0,0,${dim})` }} /></View> : null}   {/* owner 11-30: darker, so the fighters and panels stand out (bg_dim) */}
    <View style={{ position: 'absolute', top: barH, left: 0, right: 0, bottom: 0 }} pointerEvents="box-none">   {/* the battle uses the whole screen under the bar */}
      <ScreenView code="battle" transparent fill renderBox={box} /></View>
    {msg ? <Pressable onPress={() => setMsg('')} style={{ position: 'absolute', left: '15%', right: '15%', top: '45%', padding: 14, borderRadius: 10, backgroundColor: 'rgba(0,0,0,0.8)' }}><Text style={{ color: '#fff', textAlign: 'center', fontSize: 16 }}>{msg}</Text></Pressable> : null}
    {err ? <Text style={{ position: 'absolute', top: '45%', left: 0, right: 0, textAlign: 'center', color: '#fff' }}>{err}</Text> : null}
  </View>;
}

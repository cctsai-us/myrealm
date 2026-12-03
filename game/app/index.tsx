// 主畫面 (owner 11-29: like file (5).html): the theme's machine picture with live HUD on top — coins, spins gauge, BET,
// three reels and SPIN — all placed by the "home" screen layout (admin sketchboard). The server draws every spin
// (POST /api/v1/slot/spin); the reels stop one by one on its result, coins roll up, petals fall on the Japanese theme.
import { useEffect, useMemo, useRef, useState } from 'react';
import { ActivityIndicator, Animated, Easing, Image, Pressable, Text, View } from 'react-native';
import { SafeAreaView } from 'react-native-safe-area-context';
import { useFonts, TitanOne_400Regular } from '@expo-google-fonts/titan-one';
import { Bungee_400Regular } from '@expo-google-fonts/bungee';
import { LilitaOne_400Regular } from '@expo-google-fonts/lilita-one';
import { Fredoka_700Bold } from '@expo-google-fonts/fredoka';
import Outlined from '../src/Outlined';
import ScreenView, { Screen, ScreenBox } from '../src/ScreenView';
import { assetUrl, playerApi } from '../src/api';
import Petals from '../src/Petals';
import { LinearGradient } from 'expo-linear-gradient';
import Sortie from '../src/Sortie';
import Letter from '../src/Letter';
import { MenuPanel } from '../src/Menu';                          // ☰: the tabs                              // envelope: a letter, then its scene                              // 出擊準備, over this tab
import Store from '../src/Store';
import Alerts from '../src/Alerts';
import { hud } from '../src/TopBar';                              // the shared top bar shows the coins                              // two rows of real-time alerts                                  // 商店 (gems ＋)

type Bal = { coin: number; spin: number; talisman: number; sortie: number; raid: number; capsule: number };
type SlotState = { balances: Bal; bets: number[]; max_spins: number; next_spin_at: number | null; max_win: number };
type SpinOut = { reels: string[]; rewards: { kind: string; amount: number }[]; balances: Bal };
const SYM = ['coin', 'sword', 'key', 'talisman', 'hourglass', 'capsule'];
const EMOJI: Record<string, string> = { coin: '🪙', sword: '⚔️', key: '🗝️', talisman: '🧿', hourglass: '⏳', capsule: '🎁' };   // until symbol pictures are picked
const ROWS = 3;                                                     // visible rows
const STRIP = (i: number) => 60 + i * 12;                          // a long run per reel: 60, 72, 84 symbols (slot_effect.html)
const uuid = () => 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, (c) => { const r = (Math.random() * 16) | 0; return (c === 'x' ? r : (r & 3) | 8).toString(16); });
const fmt = (n: number) => n.toLocaleString('en-US');

function Reel({ i, cellH, strip, anim, pic, spinning }: { i: number; cellH: number; strip: string[]; anim: Animated.Value; pic: (s: string) => string | null; spinning: boolean }) {
  // One reel panel (slot_effect.html, owner 11-29): its own window with an inner shade and a dark top/bottom gradient
  // (the drum's curve); while flying the strip is blurred and brightened; it overshoots and settles (bezier 0.15,0.9,0.2,1.12).
  const fly = spinning ? ({ filter: 'blur(1.5px) brightness(1.2)' } as object) : {};
  return (
    <View style={{ flex: 1, overflow: 'hidden', marginHorizontal: '1.2%', backgroundColor: '#fbf7ee', borderRadius: 6, borderWidth: 2, borderColor: '#c99a3c' }}>
      <Animated.View style={[{ transform: [{ translateY: anim }] }, fly]}>
        {strip.map((s, k) => {
          const u = pic(s);
          return (
            <View key={`${i}-${k}`} style={{ height: cellH, alignItems: 'center', justifyContent: 'center' }}>
              {u ? <Image source={{ uri: u }} resizeMode="contain" style={{ width: '78%', height: '78%' }} />
                 : <Text style={{ fontSize: cellH * 0.55 }}>{EMOJI[s] ?? '❔'}</Text>}
            </View>); })}
      </Animated.View>
      <LinearGradient pointerEvents="none" colors={['rgba(40,20,5,0.55)', 'rgba(40,20,5,0)', 'rgba(40,20,5,0)', 'rgba(40,20,5,0.55)']}
                      locations={[0, 0.25, 0.75, 1]} style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0 }} />
    </View>);
}

export default function Home() {
  const [fonts] = useFonts({ TitanOne_400Regular, Bungee_400Regular, LilitaOne_400Regular, Fredoka_700Bold });   // small Latin fonts only (no 2.5 MB CJK font)
  const F = (f: string) => (fonts ? f : undefined);                 // a font once loaded
  const [st, setSt] = useState<SlotState | null>(null);
  const [coins, setCoins] = useState(0);                             // shown (rolls up)
  const [bet, setBet] = useState(1);
  const [busy, setBusy] = useState(false);
  const [spinningReels, setSpinningReels] = useState([false, false, false]);   // each reel until it stops
  const [msg, setMsg] = useState('');
  const [screen, setScreen] = useState<Screen | null>(null);
  const [bgReady, setBgReady] = useState(false);                   // the machine picture has arrived
  const [cellH, setCellH] = useState(40);
  const [strips, setStrips] = useState<string[][]>(() => [0, 1, 2].map((i) => Array.from({ length: STRIP(i) }, (_, k) => SYM[k % SYM.length])));
  const anims = useRef([0, 1, 2].map(() => new Animated.Value(0))).current;
  const pop = useRef(new Animated.Value(1)).current;
  const reelsRef = useRef<any>(null);                               // eslint-disable-line @typescript-eslint/no-explicit-any
                                                                     // the reels' place on screen: where rewards fly from

  useEffect(() => { playerApi<SlotState>('/api/v1/player/slot').then((s) => { setSt(s); setCoins(s.balances.coin); setBet(s.bets[0]); }).catch((e) => setMsg(`拉霸：${e.message}`)); }, []);
  useEffect(() => { anims.forEach((a, i) => a.setValue(-(STRIP(i) - ROWS) * cellH)); }, [cellH]);   // rest at the strip's end

  const pic = useMemo(() => (s: string) => {                          // the theme's symbol picture, if picked
    const b = screen?.boxes.find((x) => x.id === `symbol_${s}`);
    return b?.image ? assetUrl(b.image) : null;
  }, [screen]);

  const rollCoins = (from: number, to: number) => {                   // the slot's own count (the top bar counts up when the flying coins land)
    const t0 = Date.now();
    const id = setInterval(() => { const p = Math.min(1, (Date.now() - t0) / 1200); const n = Math.floor(from + (to - from) * p); setCoins(n); if (p >= 1) clearInterval(id); }, 30);
    Animated.sequence([Animated.timing(pop, { toValue: 1.22, duration: 170, useNativeDriver: true }), Animated.timing(pop, { toValue: 1, duration: 180, useNativeDriver: true })]).start();
  };

  const [letterOpen, setLetterOpen] = useState<'letter' | 'scene' | null>(null);   // the envelope's letter, or an alert's scene
  const [menuOpen, setMenuOpen] = useState(false);                    // the ☰ panel
  const [sortieOpen, setSortieOpen] = useState(false);              // 出擊準備 shown
  const [afterSpin, setAfterSpin] = useState('');
  const [gems, setGems] = useState<number | null>(null);            // hard currency (owner 11-29: shown on the slot)
  const [storeOpen, setStoreOpen] = useState(false);                    // setting sortie_after_spin: all / sword (owner 11-29: all for now)
  useEffect(() => { playerApi<{ after_spin: string; balances?: { gem: number } }>('/api/v1/player/sortie').then((x) => { setAfterSpin(x.after_spin); setGems(x.balances?.gem ?? 0); }).catch(() => {}); }, []);
  const spin = async () => {
    if (busy || !st) return;
    if (st.balances.spin < bet) { setMsg(screen?.texts.no_spins ?? ''); return; }
    setBusy(true); setMsg('');
    try {
      const r = await playerApi<SpinOut>('/api/v1/player/slot/spin', { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ bet, spin_id: uuid() }) });
      setSt({ ...st, balances: { ...st.balances, spin: r.balances.spin } });
      const next = r.reels.map((res, i) => { const s = Array.from({ length: STRIP(i) }, () => SYM[(Math.random() * SYM.length) | 0]); s[STRIP(i) - 2] = res; return s; });   // result in the middle row
      setStrips(next);
      anims.forEach((a) => a.setValue(0));
      setSpinningReels([true, true, true]);
      await Promise.all(anims.map((a, i) => new Promise<void>((ok) => {
        const dur = 2200 + i * 400;                                   // 2.2 s, then +0.4 s per reel
        setTimeout(() => setSpinningReels((x) => x.map((v, j) => (j === i ? false : v))), dur * 0.8);   // blur off just before it stops: crisp edges
        Animated.timing(a, { toValue: -(STRIP(i) - ROWS) * cellH, duration: dur,
                             easing: Easing.bezier(0.15, 0.9, 0.2, 1.12), useNativeDriver: true })   // fast, overshoot past 1.0, settle back
          .start(() => ok());
      })));
      if (r.balances.coin !== coins) rollCoins(coins, r.balances.coin);   // the slot's own count (the top bar counts up when the coins land)
      reelsRef.current?.measureInWindow((x: number, y: number, w: number, h: number) => {   // owner 12-01: rewards fly from the reels to the top bar
        const from = { x: x + w / 2, y: y + h / 2 }; const f = (screen?.styles as { fly?: { gap_ms?: number; coins_min?: number; coins_max?: number } } | undefined)?.fly ?? {};
        const got = (k: string) => r.rewards.filter((w) => w.kind === k).reduce((a, w) => a + w.amount, 0);
        let delay = 0;
        const coin = got('coin');
        if (coin > 0 && st) { const lo = f.coins_min ?? 3, hi = f.coins_max ?? 8;
          hud.fly({ kind: 'coin', from, pieces: lo + Math.round((hi - lo) * Math.min(1, coin / (st.max_win * bet))), total: r.balances.coin, delay }); delay += f.gap_ms ?? 300; }
        if (got('sortie') > 0) { hud.fly({ kind: 'attack', from, pieces: got('sortie'), total: r.balances.sortie, delay }); delay += f.gap_ms ?? 300; }
        if (got('capsule') > 0) { hud.fly({ kind: 'egg', from, pieces: got('capsule'), total: r.balances.capsule, delay }); delay += f.gap_ms ?? 300; }
        if (got('raid') > 0) hud.fly({ kind: 'raid', from, pieces: got('raid'), total: r.balances.raid, delay });   // owner 12-01: three keys = one raid
      });
      setSt((x) => (x ? { ...x, balances: r.balances } : x));
      if (afterSpin === 'all' || (afterSpin === 'sword' && r.rewards.some((w) => w.kind === 'sortie'))) setTimeout(() => setSortieOpen(true), 1000);   // 出擊準備, a second after the result
    } catch (e) { setMsg((e as Error).message); }
    setBusy(false);
  };

  const gold = { fontFamily: fonts ? 'TitanOne_400Regular' : undefined, color: '#fff9d2', textShadowColor: '#321404', textShadowOffset: { width: 0, height: 2 }, textShadowRadius: 1 };
  const renderBox = (b: ScreenBox, s: Screen) => {
    if (screen !== s) setTimeout(() => setScreen(s), 0);
    const h = (b.h / 100) * 1;                                        // (sizes come from the box itself)
    switch (b.id) {
      case 'plaque': return (                                         // 2) this spin's max win, the number only (owner 11-29: no words)
        <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
          <Outlined size={30} font={F('Bungee_400Regular')} fill="#ffd34d" stroke="#3a1a03" width={2} drop="#1c0a01">{st ? fmt(st.max_win * bet) : ''}</Outlined>
        </View>);
      case 'gem': case 'gem_plus': case 'menu': case 'envelope': case 'coin_plus': case 'coins': case 'hud_bar_coin': case 'hud_coin_icon': case 'hud_bar_gem': case 'hud_gem_icon': case 'hud_attacks': case 'hud_capsules': case 'hud_raids':
        return null;                                                  // owner 11-30: the shared top bar (src/TopBar.tsx) draws these on every screen
      case 'alerts': return s.styles?.alerts ? (
        <Alerts cfg={s.styles.alerts as any} texts={s.texts}             // eslint-disable-line @typescript-eslint/no-explicit-any
          icons={{ attack: s.boxes.find((x) => x.id === 'icon_attack')?.image ?? null, result: s.boxes.find((x) => x.id === 'icon_result')?.image ?? null }}
          onAttack={() => setSortieOpen(true)} onResult={() => setLetterOpen('scene')} />) : null;   // results: the scene page (not built yet)
      case 'spins': return (                                          // 3) spins left / max (font: Lilita One, white + blue)
        <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
          <Outlined size={16} font={F('LilitaOne_400Regular')} fill="#ffffff" stroke="#0178a8" width={1.5} drop="#003a5c">{st ? `${st.balances.spin}/${st.max_spins}` : ''}</Outlined>
        </View>);
      case 'bet': return (                                            // 4) the bet, x1 x2 … (font: Fredoka bold, brown)
        <Pressable disabled={busy} onPress={() => st && setBet(st.bets[(st.bets.indexOf(bet) + 1) % st.bets.length])}
                   style={{ flex: 1, flexDirection: 'row', alignItems: 'center', justifyContent: 'center' }}>
          <Outlined size={20} font={F('Fredoka_700Bold')} fill="#fff4dc" stroke="#3d1c05" width={1.5}>{`${s.texts.bet}${bet}`}</Outlined>
          <Text style={{ color: '#ffd84a', fontSize: 18, marginLeft: 4, textShadowColor: '#3d1c05', textShadowRadius: 2 }}>⚡</Text>   {/* on the wooden plate: light text, gold bolt */}
        </Pressable>);
      case 'reels': return (
        <View ref={reelsRef} style={{ flex: 1, flexDirection: 'row' }} onLayout={(e) => setCellH((e.nativeEvent.layout.height - 4) / ROWS)}>
          {strips.map((strip, i) => <Reel key={i} i={i} cellH={cellH} strip={strip} anim={anims[i]} pic={pic} spinning={spinningReels[i]} />)}
        </View>);
      case 'spin': return <Pressable onPress={spin} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', opacity: busy ? 0.6 : 1 }}><Outlined size={34} font={F('TitanOne_400Regular')} fill="#ffe066" stroke="#5a2a00" width={2.5} drop="#2a1200">{s.texts.spin}</Outlined></Pressable>;
      case 'sortie': return st?.balances.sortie ? <View style={{ flex: 1, backgroundColor: '#7f1d1d', borderRadius: 8, alignItems: 'center', justifyContent: 'center' }}><Text style={{ color: '#fff', fontWeight: '800' }}>{s.texts.sortie} ×{st.balances.sortie}</Text></View> : null;
      case 'spin_button': return b.image ? <Pressable onPress={spin} style={{ flex: 1 }}><Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ flex: 1 }} /></Pressable> : null;
      default: return h >= 0 ? undefined : undefined;                 // background etc.: the picture
    }
  };

  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: '#0f1016' }} edges={['top']}>
      <View style={[{ flex: 1 }, (sortieOpen || letterOpen === 'letter') && screen?.styles?.blur_under_overlay ? ({ filter: `blur(${screen.styles.blur_under_overlay}px)` } as object) : null]}>   {/* the slot blurs under 出擊準備 */}
        <ScreenView code="home" renderBox={renderBox} overlay={screen?.theme === 'japan_torii' ? <Petals /> : null} onReady={() => setBgReady(true)} />
      </View>
      {!(bgReady && (st || msg)) && (                                 // cover until the skin and the player's slot are ready: never a bare machine
        <View style={{ position: 'absolute', left: 0, right: 0, top: 0, bottom: 0, backgroundColor: '#0f1016', alignItems: 'center', justifyContent: 'center' }}>
          <Outlined size={30} font={F('TitanOne_400Regular')} fill="#ffe066" stroke="#5a2a00" width={2}>MyM8</Outlined>
          <ActivityIndicator color="#ffe066" style={{ marginTop: 16 }} />
        </View>)}
      {sortieOpen && <Sortie onClose={() => setSortieOpen(false)} />}
      {letterOpen && <Letter start={letterOpen} onClose={() => setLetterOpen(null)} />}
      {msg ? <Text style={{ position: 'absolute', top: 70, alignSelf: 'center', color: '#fff', backgroundColor: '#b91c1ccc', padding: 8, borderRadius: 6, zIndex: 99 }}>{msg}</Text> : null}
    </SafeAreaView>
  );
}

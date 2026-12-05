// The letter's scene (owner 11-29): the event's approved pages, swipe / ‹ › between them; page 3 = the rift and GO!
// (出擊準備). Layout and frames: the "scene" screen. Split out of Letter.tsx (owner 12-05); the data comes from Letter.
import { useEffect, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, Text, View } from 'react-native';   // PanResponder: scene swipes (built-in)
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl } from './api';
import { lang } from './i18n';
import Sortie from './Sortie';
import { LinearGradient } from 'expo-linear-gradient';              // the smooth dark band (already a dependency)
import { useTopBarHeight } from './TopBar';                       // the top bar's real height (px)

// One figure in a scene (owner 12-05): as tall as the phone allows — the scene height under the top bar, minus her
// name line; width follows the picture. Columns share the width; a wide picture overflows its column (figures overlap).
function Fig({ uri, name, crop, height, width }: { uri: string; name: string; crop: number; height: number; width: number }) {   // height: px available; width: share of the row
  const [aspect, setAspect] = useState(0);                           // the picture's width / height
  useEffect(() => { Image.getSize(uri, (iw, ih) => setAspect(iw / ih), () => {}); }, [uri]);
  const NAME = 22;                                                   // the name line under her feet (px)
  const ih = Math.max(0, height - NAME) / crop;                      // the picture's drawn height: its shown share fills the height
  const iw = ih * aspect;                                            // its drawn width (the picture's own shape)
  return <View style={{ width: `${width * 100}%`, height, justifyContent: 'flex-end', alignItems: 'center' }}>
    {aspect > 0 && <View style={{ width: iw, height: ih * crop, overflow: 'hidden' }}>{/* the shown share (scene style figure_crop) */}
      <Image source={{ uri }} resizeMode="stretch" style={{ position: 'absolute', top: 0, left: 0, width: iw, height: ih }} /></View>}
    <View style={{ height: NAME, justifyContent: 'center' }}><Outlined size={14} fill="#fff9d2" stroke="#1a0d04" width={1.5}>{name}</Outlined></View>
  </View>;
}

export type T4 = Record<string, string | null | undefined>;
export type Page = { kind: string; image: string; text: T4; figures?: { id: string; name: T4; image: string }[] };   // figures: who is in this scene (owner 12-02)
export type Rift = { id: string; name: T4; nickname: T4; level: number; image: string | null };   // this player's rift in this event (owner 11-30)
export type Data = { era_code: string; event_id: string; era: T4; site: T4; letter: T4; event: T4; pages: Page[]; rift: Rift | null;
  prev_id?: string | null; next_id?: string | null };   // inbox letters: the newer / older letter (owner 12-05: << >>)
export const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || '' : '');   // one language of a 4-language text

export default function Scene({ d, onClose }: { d: Data | null; onClose: () => void }) {   // the event's pages (screen "scene"); d null = still loading
  const [shade, setShade] = useState<{ from: number; dark: number } | null>(null);   // the dark band (scene style shade, admin)
  const [sceneOp, setSceneOp] = useState(1);                         // the scene picture's opacity (scene style scene_opacity, admin)
  const [i, setI] = useState(0);                                     // scene page
  const [sortie, setSortie] = useState(false);                       // 出擊準備 over the scene (owner 11-29: from the 3rd page's GO!)
  const barH = useTopBarHeight();                                    // the top bar's real height on this phone (px)
  const [sceneH, setSceneH] = useState(0);                           // the scene's real height on this phone (px)
  const [figCrop, setFigCrop] = useState(1);                         // the shown share of each figure (scene style figure_crop, admin)
  const [levelText, setLevelText] = useState('');                    // owner 12-05: the rift's level word (scene text 'level', admin)
  useEffect(() => { setI(0); }, [d]);                                // a new letter: its scene from page 1 (was in Letter's fetch)
  const place = d ? [tx(d.era), tx(d.site)].filter(Boolean).join('·') : '';
  const pages = d?.pages ?? [];
  const turn = (k: number) => setI((x) => Math.max(0, Math.min(pages.length - 1, x + k)));
  const turnRef = useRef(turn); turnRef.current = turn;              // the latest page count inside the responder
  const swipe = useRef(PanResponder.create({                         // owner 12-02: swipe between the 3 scenes
    onMoveShouldSetPanResponderCapture: (_, g) => Math.abs(g.dx) > 12 && Math.abs(g.dx) > Math.abs(g.dy) * 1.5,   // only a clear sideways move; taps stay taps
    onPanResponderRelease: (_, g) => {                               // the finger lifted
      if (g.dx <= -50) turnRef.current(1);                           // to the left: next scene
      else if (g.dx >= 50) turnRef.current(-1);                      // to the right: previous scene
    },
  })).current;

  const p = pages[i];
  const who = p?.kind === 'rift' ? (d?.rift?.image ? [{ id: d.rift.id, name: d.rift.name, level: d.rift.level, image: d.rift.image }] : []) : (p?.figures ?? []);   // page 3: the player's rift as the one figure (owner 12-05)
  const sceneBox = (b: ScreenBox, s: Screen) => {
    const rift = p?.kind === 'rift';                                 // 3rd page: 斷紋 will change history -> GO!
    switch (b.id) {
      case 'go_button': return rift ? undefined : null;              // the button picture only on that page
      case 'go': return rift ? <Pressable onPress={() => setSortie(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
        <Outlined size={30} font={s.styles?.fonts?.button} fill="#fff9d2" stroke="#321404" width={2.5} drop="#210d02">{s.texts.go ?? ''}</Outlined></Pressable> : null;
      case 'figures': { const st = (s.styles ?? {}) as { scene_opacity?: number; figure_crop?: number; shade?: { from: number; dark: number } };
        if (st.shade && shade?.from !== st.shade.from) setTimeout(() => setShade(st.shade!), 0);   // the dark band's numbers (scene style)
        if (st.scene_opacity != null && st.scene_opacity !== sceneOp) setTimeout(() => setSceneOp(st.scene_opacity!), 0);
        if ((s.texts.level ?? '') !== levelText) setTimeout(() => setLevelText(s.texts.level ?? ''), 0);   // owner 12-05: 「平八 等級 1」
        if ((st.figure_crop ?? 1) !== figCrop) setTimeout(() => setFigCrop(st.figure_crop ?? 1), 0);   // owner 12-05: figures are drawn below, sized by the phone
        return null; }
      case 'picture': return null;                                   // drawn full screen behind the stage (below)
      case 'place': return <View style={{ flex: 1, justifyContent: 'center' }}>
        <Outlined size={15} fill="#fff9d2" stroke="#1a0d04" width={1.5}>{[place, tx(d?.event)].filter(Boolean).join('·')}</Outlined></View>;
      case 'dots': return <View style={{ flex: 1, flexDirection: 'row', justifyContent: 'center', alignItems: 'center', gap: 6 }}>
        {pages.map((_, j) => <View key={j} style={{ width: 7, height: 7, borderRadius: 999, backgroundColor: j === i ? '#fff' : 'rgba(255,255,255,0.45)' }} />)}</View>;
      case 'arrow_left': return i > 0 ? undefined : null;            // first page: no ‹
      case 'arrow_right': return i < pages.length - 1 ? undefined : null;   // last page: no ›
      case 'prev': return i > 0 ? <Pressable onPress={() => turn(-1)} style={{ flex: 1 }} /> : null;
      case 'next': return i < pages.length - 1 ? <Pressable onPress={() => turn(1)} style={{ flex: 1 }} /> : null;
      case 'text': case 'text_rift':                                 // owner 12-02: pages 1-2 low near the bottom (text); page 3 above GO! (text_rift)
        if ((b.id === 'text_rift') !== (p?.kind === 'rift')) return null;
        return <View style={{ flex: 1, justifyContent: 'flex-end' }}>
        <Text style={{ color: '#fff', fontSize: 16, lineHeight: 26, textShadowColor: '#000', textShadowRadius: 4 }}>{p ? tx(p.text) : ''}</Text></View>;
      case 'close': return <Pressable onPress={onClose} style={{ flex: 1 }}>{b.image && <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} />}</Pressable>;
      default: return undefined;
    }
  };

  return (
    <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 100, backgroundColor: '#000' }}>
      <View style={{ flex: 1 }} onLayout={(e) => setSceneH(e.nativeEvent.layout.height)} {...(sortie ? {} : swipe.panHandlers)}>{/* swipes off under 出擊準備 */}   {/* the scene blurs under 出擊準備, like the slot */}
      {p && <Image source={{ uri: assetUrl(p.image)! }} resizeMode="cover" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, opacity: sceneOp }} />}   {/* the 9:16 scene, full screen; owner 12-02: faded so the figures stand out (scene style scene_opacity) */}
      {shade && <LinearGradient colors={['rgba(0,0,0,0)', `rgba(0,0,0,${shade.dark})`]} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: `${100 - shade.from}%` }} />}   {/* owner 12-02: the whole bottom part, clear at its top, dark at the bottom (scene style shade) */}
      <View pointerEvents="none" style={{ position: 'absolute', top: barH, left: 0, right: 0, bottom: 0, flexDirection: 'row', justifyContent: 'center', alignItems: 'flex-end' }}>
        {who.map((f, _, all) => <Fig key={f.id} uri={assetUrl(f.image)!} name={tx(f.name) + ('level' in f && f.level ? ` ${levelText} ${f.level}` : '')} crop={figCrop} height={sceneH - barH} width={1 / all.length} />)}
      </View>
      <ScreenView code="scene" transparent top fill renderBox={sceneBox} />   {/* owner 12-02: fill: the layout spans the whole phone height, so "near the bottom" is the real bottom */}
      </View>
      {sortie && d && <Sortie target={{ era: d.era_code, event: d.event_id, rift: d.rift?.id ?? null, level: d.rift?.level ?? null }} onClose={() => setSortie(false)} />}   {/* × : back to the scene; owner 12-05: page 3's rift is the VS rift */}
    </View>);
}

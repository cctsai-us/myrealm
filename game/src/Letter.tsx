// The slot's envelope (owner 11-29): a letter (the site's letter from era.json), then its scene (the event's approved
// pages). Data: GET /api/v1/player/letter (a random scene). Layouts and frames: the "letter" and "scene" screens.
import { useEffect, useRef, useState } from 'react';
import { Image, PanResponder, Pressable, ScrollView, Text, View } from 'react-native';   // PanResponder: scene swipes (built-in)
import { useFonts } from 'expo-font';
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import Sortie from './Sortie';
import { LinearGradient } from 'expo-linear-gradient';              // the smooth dark band (already a dependency)

// One figure in a scene (owner 12-02): the upper body. The picture (cut out, figure in the middle) is drawn `zoom` times
// the column's width, centred, top-aligned, and only its top `crop` share shows (scene styles figure_zoom, figure_crop).
function Fig({ uri, name, crop, zoom, width }: { uri: string; name: string; crop: number; zoom: number; width: number }) {   // width: share of the box per figure
  const [w, setW] = useState(0);                                     // the column's width
  const [h, setH] = useState(0);                                     // the column's height
  const [aspect, setAspect] = useState(0);                           // the picture's width / height
  useEffect(() => { Image.getSize(uri, (iw, ih) => setAspect(iw / ih), () => {}); }, [uri]);
  const NAME = 22;                                                   // the name line under her feet (px)
  const ih = aspect ? Math.min((w * zoom) / aspect, Math.max(0, h - NAME) / crop) : 0;   // the picture's drawn height: its shown share fits above the name
  const iw = ih * aspect;                                            // its drawn width
  return <View style={{ width: `${width * 100}%`, height: '100%', justifyContent: 'flex-end', alignItems: 'center' }}
               onLayout={(e) => { setW(e.nativeEvent.layout.width); setH(e.nativeEvent.layout.height); }}>
    {ih > 0 && <View style={{ width: w, height: ih * crop, overflow: 'hidden' }}>   {/* the shown share (scene style figure_crop) */}
      <Image source={{ uri }} resizeMode="stretch" style={{ position: 'absolute', top: 0, left: (w - iw) / 2, width: iw, height: ih }} /></View>}
    <View style={{ height: NAME, justifyContent: 'center' }}><Outlined size={14} fill="#fff9d2" stroke="#1a0d04" width={1.5}>{name}</Outlined></View>   {/* owner 12-02: her name under her feet */}
  </View>;
}

type T4 = Record<string, string | null | undefined>;
type Page = { kind: string; image: string; text: T4; figures?: { id: string; name: T4; image: string }[] };   // figures: who is in this scene (owner 12-02)
type Rift = { id: string; name: T4; nickname: T4; level: number; image: string | null };   // this player's rift in this event (owner 11-30)
type Data = { era_code: string; event_id: string; era: T4; site: T4; letter: T4; event: T4; pages: Page[]; rift: Rift | null };
const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || '' : '');   // one language of a 4-language text

export default function Letter({ start, onClose }: { start: 'letter' | 'scene'; onClose: () => void }) {
  useFonts({ AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf'), LuckiestGuy: require('../assets/fonts/LuckiestGuy.ttf') });   // 隸書 head (era / site letters)
  const [d, setD] = useState<Data | null>(null);
  const [err, setErr] = useState('');
  const [view, setView] = useState(start);                           // letter first, or straight to the scene (an alert's →)
  const [shade, setShade] = useState<{ from: number; dark: number } | null>(null);   // the dark band (scene style shade, admin)
  const [sceneOp, setSceneOp] = useState(1);                         // the scene picture's opacity (scene style scene_opacity, admin)
  const [i, setI] = useState(0);                                     // scene page
  const [sortie, setSortie] = useState(false);                       // 出擊準備 over the scene (owner 11-29: from the 3rd page's GO!)
  const [blur, setBlur] = useState(0);                               // the scene screen's blur under 出擊準備 (px)
  useEffect(() => { playerApi<Data>('/api/v1/player/letter').then(setD).catch((e) => setErr((e as Error).message)); }, []);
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

  const letterBox = (b: ScreenBox, s: Screen) => {
    switch (b.id) {
      case 'head': return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>   {/* 本能寺之變·安土城 */}
        <Text numberOfLines={1} style={{ color: '#8b1a1a', fontSize: 22, fontFamily: s.styles?.fonts?.title }}>{place}</Text></View>;
      case 'body': return <ScrollView style={{ flex: 1 }} contentContainerStyle={{ paddingHorizontal: 6, paddingBottom: 8 }}>   {/* the whole letter, scrolls */}
        {(() => {                                                      // 3 lines (08, owner 11-30): title, body (≤50 字), ——signer
          const [title, ...rest] = (d ? tx(d.letter) : err).split('\n');
          const sign = rest.length > 1 && rest[rest.length - 1].startsWith('——') ? rest.pop() : '';
          return <>
            <Text style={{ color: '#8b1a1a', fontSize: 22, fontWeight: '900', textAlign: 'center', marginTop: 6, marginBottom: 14 }}>{title}</Text>
            <Text style={{ color: '#3a2a1a', fontSize: 17, lineHeight: 30 }}>{rest.join('\n')}</Text>
            {sign ? <Text style={{ color: '#3a2a1a', fontSize: 16, textAlign: 'right', marginTop: 18 }}>{sign}</Text> : null}
          </>;
        })()}</ScrollView>;
      case 'go': return <Pressable disabled={!pages.length} onPress={() => { setI(0); setView('scene'); }} style={{ flex: 1 }} />;   // the button's own arrow, no words
      case 'close': return <Pressable onPress={onClose} style={{ flex: 1 }}>{b.image && <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} />}</Pressable>;
      default: return undefined;                                     // frames: drawn by ScreenView
    }
  };

  const p = pages[i];
  const sceneBox = (b: ScreenBox, s: Screen) => {
    if (s.styles?.blur_under_overlay !== undefined && blur !== s.styles.blur_under_overlay) setTimeout(() => setBlur(s.styles!.blur_under_overlay!), 0);
    const rift = p?.kind === 'rift';                                 // 3rd page: 斷紋 will change history -> GO!
    switch (b.id) {
      case 'go_button': return rift ? undefined : null;              // the button picture only on that page
      case 'go': return rift ? <Pressable onPress={() => setSortie(true)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>
        <Outlined size={30} font={s.styles?.fonts?.button} fill="#fff9d2" stroke="#321404" width={2.5} drop="#210d02">{s.texts.go ?? ''}</Outlined></Pressable> : null;
      case 'figures': { const st = (s.styles ?? {}) as { scene_opacity?: number; figure_crop?: number; figure_zoom?: number; figure_width?: number; shade?: { from: number; dark: number } };
        if (st.shade && shade?.from !== st.shade.from) setTimeout(() => setShade(st.shade!), 0);   // the dark band's numbers (scene style)
        if (st.scene_opacity != null && st.scene_opacity !== sceneOp) setTimeout(() => setSceneOp(st.scene_opacity!), 0);
        return <View style={{ flex: 1, flexDirection: 'row', justifyContent: 'center', alignItems: 'flex-end', overflow: 'hidden' }}>   {/* never past the box */}
          {(p?.figures ?? []).map((f) => <Fig key={f.id} uri={assetUrl(f.image)!} name={tx(f.name)} crop={st.figure_crop ?? 1} zoom={st.figure_zoom ?? 1} width={Math.min(st.figure_width ?? 1, 1 / Math.max(1, p!.figures!.length))} />)}
        </View>; }
      case 'picture': return null;                                   // drawn full screen behind the stage (below)
      case 'rift': return rift && d?.rift?.image ? <Image source={{ uri: assetUrl(d.rift.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null;   // page 3 only (owner 11-30); a box in the scene screen places it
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

  if (view === 'letter')
    return <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 100 }} pointerEvents="box-none">
      <ScreenView code="letter" transparent top renderBox={letterBox} /></View>;
  return (
    <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 100, backgroundColor: '#000' }}>
      <View style={[{ flex: 1 }, sortie && blur ? ({ filter: `blur(${blur}px)` } as object) : null]} {...(sortie ? {} : swipe.panHandlers)}>   {/* swipes off under 出擊準備 */}   {/* the scene blurs under 出擊準備, like the slot */}
      {p && <Image source={{ uri: assetUrl(p.image)! }} resizeMode="cover" style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, opacity: sceneOp }} />}   {/* the 9:16 scene, full screen; owner 12-02: faded so the figures stand out (scene style scene_opacity) */}
      {shade && <LinearGradient colors={['rgba(0,0,0,0)', `rgba(0,0,0,${shade.dark})`]} style={{ position: 'absolute', left: 0, right: 0, bottom: 0, height: `${100 - shade.from}%` }} />}   {/* owner 12-02: the whole bottom part, clear at its top, dark at the bottom (scene style shade) */}
      <ScreenView code="scene" transparent top fill renderBox={sceneBox} />   {/* owner 12-02: fill: the layout spans the whole phone height, so "near the bottom" is the real bottom */}
      </View>
      {sortie && d && <Sortie target={{ era: d.era_code, event: d.event_id }} onClose={() => setSortie(false)} />}   {/* × : back to the scene */}
    </View>);
}

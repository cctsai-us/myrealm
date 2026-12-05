// The slot's envelope (owner 11-29): a letter (the site's letter from era.json), then its scene (the event's approved
// pages). Data: GET /api/v1/player/letter (a random scene). Layouts and frames: the "letter" and "scene" screens.
import { useEffect, useState } from 'react';
import { Image, Pressable, ScrollView, Text, View } from 'react-native';
import { useFonts } from 'expo-font';
import ScreenView, { Screen, ScreenBox } from './ScreenView';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import Scene, { Data, tx } from './Scene';                     // the scene (owner 12-05: its own file)
import { dimStyle, useDim } from './overlay';                        // owner 12-05: the same darkening for every pop-up



export default function Letter({ start, id, onClose }: { start: 'letter' | 'scene'; id?: string; onClose: () => void }) {   // id: an inbox letter (owner 12-04)   // id: an inbox letter (owner 12-04)
  useFonts({ AoyagiReishoTitle: require('../assets/fonts/AoyagiReishoTitle.ttf'), LuckiestGuy: require('../assets/fonts/LuckiestGuy.ttf') });   // 隸書 head (era / site letters)
  const [d, setD] = useState<Data | null>(null);
  const dim = useDim();                                              // overlay_rules.dim
  const [cur, setCur] = useState(id);                                // the inbox letter shown now (<< >> move it)
  const prevTo = d?.prev_id ?? null;                                 // << : the newer letter (the inbox's order)
  const nextTo = d?.next_id ?? null;                                 // >> : the older letter
  const [err, setErr] = useState('');
  const [view, setView] = useState(start);                           // letter first, or straight to the scene (an alert's →)
  useEffect(() => { (cur ? playerApi<Data>(`/api/v1/player/letters/${cur}/open`, { method: 'POST' }) : playerApi<Data>('/api/v1/player/letter'))   // inbox letter: stores the click ts; else a random scene (alerts)
    .then((x) => setD(x)).catch((e) => setErr((e as Error).message)); }, [cur]);   // a new letter: its scene from page 1
  const place = d ? [tx(d.era), tx(d.site)].filter(Boolean).join('·') : '';
  const pages = d?.pages ?? [];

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
      case 'go': return <Pressable disabled={!pages.length} onPress={() => setView('scene')} style={{ flex: 1 }} />;   // the button's own arrow, no words
      case 'prev_letter': case 'next_letter': {                      // owner 12-05: << newer letter, >> older letter (inbox letters only)
        if (!cur) return null;                                       // a random scene (alerts): no inbox
        const to = b.id === 'prev_letter' ? prevTo : nextTo;         // none that way: greyed (owner 12-05: << >> always shown)
        return <Pressable disabled={to == null} onPress={() => to != null && setCur(to)} style={{ flex: 1, alignItems: 'center', justifyContent: 'center', opacity: to == null ? 0.35 : 1 }}>
          <Outlined size={24} fill="#fff9d2" stroke="#3d1c05" width={2}>{s.texts[b.id === 'prev_letter' ? 'prev' : 'next'] ?? ''}</Outlined></Pressable>; }
      case 'close': return <Pressable onPress={onClose} style={{ flex: 1 }}>{b.image && <Image source={{ uri: assetUrl(b.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} />}</Pressable>;
      default: return undefined;                                     // frames: drawn by ScreenView
    }
  };


  if (view === 'letter')
    return <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 100 }} pointerEvents="box-none">
      {(dim.dim > 0 || dim.blur > 0) && <View pointerEvents="none" style={dimStyle(dim)} />}   {/* the slot behind, darker (overlay_rules.dim) */}
      <ScreenView code="letter" transparent top renderBox={letterBox} /></View>;
  return <Scene d={d} onClose={onClose} />;                          // the scene of this letter (src/Scene.tsx)
}

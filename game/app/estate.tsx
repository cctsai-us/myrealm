// 我的莊園 (owner 12-04): country map -> tap a landmark -> its 商業區 3D; ?district=<id> opens the 3D at once.
import { useEffect, useMemo, useState } from 'react';                  // state, layout once per district
import { Animated, Pressable, Text, View } from 'react-native';        // page, map fade, breadcrumb, info line
import { useLocalSearchParams } from 'expo-router';                    // ?district=<id>
import { assetUrl, playerApi } from '../src/api';                      // signed-in calls; /api/v1/assets -> full URL
import { lang, t } from '../src/i18n';                                 // names + labels in 4 languages
import DistrictCanvas from '../src/district/Canvas';                   // 3D (web) / stand-in (phones)
import TaiwanMap, { type Point } from '../src/world/TaiwanMap';        // the 2.5D map (web) / stand-in (phones)
import { layout, type Building, type Rules } from '../src/district/layout';
import type { Look, SkyIn } from '../src/district/Scene';
import { useTopBarHeight } from '../src/TopBar';                     // pages start under the shared top bar
type M = { name: Record<string, string>; image: string; sea: string; points: Point[] };   // GET /player/maps/current
type D = { id: string; rules: Rules & { look: Look }; heights: { n: number; h: number[] } | null; terrain_m: number | null;   // GET /player/districts/<id>
  view: { center: { lat: number; lon: number }; camera: SkyIn['cam'] } | null; weather: SkyIn['w'] };   // Metros params; live weather (owner 12-04)

export default function Page() {
  const { district } = useLocalSearchParams<{ district?: string }>();  // a link straight to one district
  const barH = useTopBarHeight();                                      // under the shared top bar (like friends.tsx)
  const [m, setM] = useState<M | null>(null), [d, setD] = useState<D | null>(null);   // the map; the open district
  const [err, setErr] = useState<string | null>(null), [pick, setPick] = useState<Building | null>(null);
  const [cover, setCover] = useState(true), fade = useMemo(() => new Animated.Value(1), []);   // the map stays on top until the 3D is drawn
  const ready = () => Animated.timing(fade, { toValue: 0, duration: 600, useNativeDriver: false }).start(() => setCover(false));   // then fades out
  const back = () => { setD(null); setPick(null); fade.setValue(1); setCover(true); };   // 臺灣: the map again
  const open = (id: string) => playerApi<D>(`/api/v1/player/districts/${encodeURIComponent(id)}`).then(setD).catch((e) => setErr((e as Error).message));
  useEffect(() => { playerApi<M>('/api/v1/player/maps/current').then(setM).catch((e) => setErr((e as Error).message));
    if (district) open(district); }, [district]);
  const lay = useMemo(() => (d ? layout(d.id, d.rules) : null), [d]);   // same id = same town
  const here = m?.points.find((p) => p.district === d?.id);             // the landmark of the open district
  const name = (n?: Record<string, string> | null) => (n ? n[lang()] || n.zh_tw : '');
  if (err) return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Text>{err}</Text></View>;
  return (
    <View style={{ flex: 1, paddingTop: barH }}>
      {d && lay && <DistrictCanvas id={d.id} lay={lay} r={d.rules} look={d.rules.look} heights={d.heights} terrainM={d.terrain_m}
        sky={d.view ? { lat: d.view.center.lat, lon: d.view.center.lon, w: d.weather, cam: d.view.camera } : null} onPick={setPick} onReady={ready} />}
      {m && cover && <Animated.View pointerEvents={d ? 'none' : 'auto'} style={{ position: 'absolute', left: 0, right: 0, top: barH, bottom: 0, opacity: fade }}>
        <TaiwanMap image={assetUrl(m.image)!} sea={m.sea} points={m.points} onEnter={open} /></Animated.View>}{/* over the 3D while it loads */}
      <View style={{ position: 'absolute', left: 10, top: barH + 10, flexDirection: 'row', backgroundColor: '#fffe', paddingHorizontal: 11, paddingVertical: 6, borderRadius: 9 }}>
        <Pressable onPress={back}><Text style={{ color: '#1a5fb4' }}>{name(m?.name)}</Text></Pressable>
        {d && <Text>{` › ${name(here?.name)}`}</Text>}</View>{/* 臺灣 › 台北101 */}
      {pick && <Text style={{ position: 'absolute', left: 12, bottom: 12, backgroundColor: '#fff', padding: 8, borderRadius: 8 }}>
        {`${t(`district_${pick.kind}`)} · (${pick.x}, ${pick.z}) · ${pick.floors}F`}</Text>}
    </View>);
}

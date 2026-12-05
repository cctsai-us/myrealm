// One maid's facts (owner 12-05, shared by the hire card and 我的女僕's picture view): level pill, four stats with bars
// (colours as the battle panels), daily wage with the coin. Words come from the calling screen (admin texts).
import { Image, Text, View } from 'react-native';
import Outlined from './Outlined';
import { assetUrl } from './api';
import type { Screen } from './ScreenView';
import type { St } from './maidKit';

const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
const COLOR: Record<string, string> = { strength: '#c0392b', intelligence: '#2f6fb5', endurance: '#2e8b57', stamina: '#d08a1e' };   // same as the battle panels

export default function MaidInfo({ level, stats, wage, s, words, coin }: { level: number; stats: Record<string, St>; wage: number | null;
  s: Screen; words: { level: string; wage: string; per_day: string }; coin: string | null }) {
  const t = (k: string) => s.texts[k] ?? '';                          // stat names: the screen's own keys (strength …)
  const f = s.styles?.fonts ?? {};
  const row = (k: string) => { const v = stats[k]; if (!v) return null; const pct = v.value != null && v.max ? Math.min(1, v.value / v.max) : 0;
    return <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
      <Text style={{ color: '#fff3d6', fontSize: 14, width: 34 }}>{t(k)}</Text>
      <View style={{ width: 28, alignItems: 'flex-end' }}><Outlined size={14} font={f.number} fill="#fff9d2" stroke="#1a0d04" width={1.2}>{String(v.value ?? '—')}</Outlined></View>
      <View style={{ flex: 1, height: 11, borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.55)', borderWidth: 1, borderColor: 'rgba(214,178,94,0.7)', overflow: 'hidden' }}>
        <View style={{ width: `${pct * 100}%`, height: '100%', backgroundColor: COLOR[k] }} /></View>
    </View>; };
  return <View style={{ justifyContent: 'center', gap: 8 }}>
    <View style={{ alignSelf: 'flex-start', paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999, backgroundColor: '#7a4a12', borderWidth: 1.5, borderColor: '#ffd36a' }}>
      <Outlined size={15} font={f.number} fill="#fff9d2" stroke="#2a1205" width={1.2}>{`${words.level} ${level}`}</Outlined></View>
    {STATS.map(row)}
    {wage != null && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 6, marginTop: 4 }}>   {/* setting maid_wage_by_level */}
      <Text style={{ color: '#fff3d6', fontSize: 14 }}>{words.wage}</Text>
      {coin ? <Image source={{ uri: assetUrl(coin)! }} resizeMode="contain" style={{ width: 22, height: 22 }} /> : null}
      <Outlined size={15} font={f.number} fill="#fff9d2" stroke="#321404" width={1.2}>{wage.toLocaleString('en-US')}</Outlined>
      <Text style={{ color: '#fff3d6', fontSize: 14 }}>{words.per_day}</Text></View>}
  </View>;
}

// 女僕詳細卡 (owner 12-01): her big picture, level, four stats, daily wage, state; 上課 (fee + hours from training_rules;
// she cannot sortie or raid while in class) or, in class, 用寶石立刻上完. No class button while training_rules is unset.
// Data: one row of GET /api/v1/player/maids. Texts: the "maids" screen (admin, 4 languages).
import { useEffect, useState } from 'react';
import { Image, Pressable, Text, View } from 'react-native';
import Outlined from './Outlined';
import { assetUrl, playerApi } from './api';
import { lang } from './i18n';
import { hud } from './TopBar';
import type { Screen } from './ScreenView';

type T4 = Record<string, string | null | undefined>;
type St = { value: number | null; max: number; level?: number };
export type MyMaid = { id: string; kind: string; name: T4; level: number; wage: number; image: string | null; unpaid_days: number;
                       training: { to: number; until: number } | null; busy: boolean; stats: Record<string, St> };
export type Training = { levels: Record<string, { fee: number; hours: number }>; gems_per_hour: number } | null;
export const STATS = ['strength', 'intelligence', 'endurance', 'stamina'] as const;
export const COLOR: Record<string, string> = { strength: '#c0392b', intelligence: '#2f6fb5', endurance: '#2e8b57', stamina: '#d08a1e' };   // as the battle panels
export const tx = (x?: T4 | null) => (x ? x[lang()] || x.zh_tw || '' : '');   // one language of a 4-language text
export const hms = (ms: number) => { const s = Math.max(0, Math.floor(ms / 1000)); const p = (n: number) => String(n).padStart(2, '0');
  return `${p(Math.floor(s / 3600))}:${p(Math.floor(s / 60) % 60)}:${p(s % 60)}`; };
export const fill = (s: string, v: Record<string, string | number>) => Object.entries(v).reduce((a, [k, x]) => a.replace(`{${k}}`, String(x)), s);   // "{n}" -> 3

export function StatRows({ m, s, size = 14, showNum = true }: { m: { stats: Record<string, St> }; s: Screen; size?: number; showNum?: boolean }) {   // the four bars
  return <View style={{ gap: size > 12 ? 8 : 4 }}>{STATS.filter((k) => m.stats[k]).map((k) => { const v = m.stats[k]; const pct = v.value != null && v.max ? Math.min(1, v.value / v.max) : 0;
    return <View key={k} style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
      <Text style={{ color: '#fff3d6', fontSize: size, width: size * 2.4 }}>{s.texts[k] ?? ''}</Text>
      {showNum && <View style={{ width: size * 2, alignItems: 'flex-end' }}><Outlined size={size} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#1a0d04" width={1.2}>{String(v.value ?? '—')}</Outlined></View>}
      <View style={{ flex: 1, height: size * 0.75, borderRadius: 999, backgroundColor: 'rgba(0,0,0,0.55)', borderWidth: 1, borderColor: 'rgba(214,178,94,0.7)', overflow: 'hidden' }}>
        <View style={{ width: `${pct * 100}%`, height: '100%', backgroundColor: COLOR[k] }} /></View>
    </View>; })}</View>;
}

export default function MaidCard({ m, s, training, coinIcon, onClose, onChanged }: { m: MyMaid; s: Screen; training: Training; coinIcon: string | null; onClose: () => void; onChanged: () => void }) {
  const t = (k: string) => s.texts[k] ?? '';
  const [now, setNow] = useState(Date.now());                         // the class countdown
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  useEffect(() => { const id = setInterval(() => setNow(Date.now()), 1000); return () => clearInterval(id); }, []);
  const step = training?.levels[String(m.level)];                     // her next class (none at the top level)
  const left = m.training ? m.training.until - now : 0;
  const gems = training ? Math.ceil(Math.max(0, left) / 3_600_000) * training.gems_per_hour : 0;   // per started hour left (server rule)
  const act = (path: string) => { if (busy) return; setBusy(true);
    playerApi(`/api/v1/player/maids/${m.id}/${path}`, { method: 'POST' }).then(() => { hud.refresh(); onChanged(); })
      .catch((e) => setMsg((e as Error).message)).finally(() => setBusy(false)); };
  const button = (label: string, sub: string, onPress: () => void) => <Pressable disabled={busy} onPress={onPress}
    style={{ alignSelf: 'stretch', paddingVertical: 8, borderRadius: 10, alignItems: 'center', borderWidth: 2, borderColor: '#d6b25e', backgroundColor: '#c9932b', opacity: busy ? 0.6 : 1 }}>
    <Text style={{ color: '#2a1205', fontSize: 17, fontWeight: '800' }}>{label}</Text>   {/* plain font: the title font lacks some characters (立) */}
    {sub ? <Text style={{ color: '#2a1205', fontSize: 12 }}>{sub}</Text> : null}</Pressable>;

  return <Pressable onPress={onClose} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, backgroundColor: 'rgba(0,0,0,0.6)', justifyContent: 'center', padding: '5%', zIndex: 50 }}>
    <Pressable onPress={() => {}} style={{ borderRadius: 14, borderWidth: 2, borderColor: '#d6b25e', backgroundColor: 'rgba(16,48,34,0.97)', padding: 14, gap: 10 }}>
      <Text numberOfLines={1} style={{ color: '#ffe9a8', fontSize: 22, textAlign: 'center', fontFamily: s.styles?.fonts?.title }}>{tx(m.name)}</Text>
      <View style={{ height: 300, borderRadius: 10, overflow: 'hidden', backgroundColor: 'rgba(0,0,0,0.35)' }}>
        {m.image ? <Image source={{ uri: assetUrl(m.image)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : null}</View>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 10 }}>
        <View style={{ paddingHorizontal: 10, paddingVertical: 2, borderRadius: 999, backgroundColor: '#7a4a12', borderWidth: 1.5, borderColor: '#ffd36a' }}>
          <Outlined size={15} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#2a1205" width={1.2}>{`${t('level')} ${m.level}`}</Outlined></View>
        {m.wage > 0 && <View style={{ flexDirection: 'row', alignItems: 'center', gap: 5 }}>
          <Text style={{ color: '#fff3d6', fontSize: 14 }}>{t('wage')}</Text>
          {coinIcon ? <Image source={{ uri: assetUrl(coinIcon)! }} resizeMode="contain" style={{ width: 20, height: 20 }} /> : null}
          <Outlined size={15} font={s.styles?.fonts?.number} fill="#fff9d2" stroke="#321404" width={1.2}>{m.wage.toLocaleString('en-US')}</Outlined>
          <Text style={{ color: '#fff3d6', fontSize: 14 }}>{t('per_day')}</Text></View>}
      </View>
      <StatRows m={m} s={s} />
      {m.unpaid_days > 0 && <Text style={{ color: '#ff8a7a', fontSize: 14 }}>{fill(t('unpaid'), { n: m.unpaid_days })}</Text>}
      {m.training ? <>
          <Text style={{ color: '#ffd36a', fontSize: 14, textAlign: 'center' }}>{fill(t('in_class'), { time: hms(left) })}</Text>
          {training && button(t('skip').replace('{gems}', String(gems)), '', () => act('train/skip'))}</>
        : training && !m.busy ? (step ? button(t('train'), fill(t('train_cost'), { fee: step.fee.toLocaleString('en-US'), hours: step.hours }), () => act('train'))
          : <Text style={{ color: '#f1e2bf', fontSize: 14, textAlign: 'center' }}>{t('top_level')}</Text>) : null}
      {msg ? <Text style={{ color: '#ffb4a8', fontSize: 13, textAlign: 'center' }}>{msg}</Text> : null}
      <Pressable onPress={onClose} style={{ alignSelf: 'center', paddingVertical: 6, paddingHorizontal: 18 }}><Text style={{ color: '#f1e2bf', fontSize: 15 }}>{t('close')}</Text></Pressable>
    </Pressable>
  </Pressable>;
}

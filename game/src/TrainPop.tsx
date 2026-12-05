// 我的女僕 › [+] (owner 12-05): "送 {maid} 去上 {stat} 課（Lv.N）· 經費 $XX,XXX [+] · 時間 X 小時 Y 分" and 送去上課.
// Fee / hours come from the server (training_rules formulas at her level); [+] by the fee opens the shop for coins.
// POST /api/v1/player/maids/{id}/train {stat}. Texts: the "maids" screen (admin, 4 languages).
import { useState } from 'react';
import { Pressable, Text, View } from 'react-native';
import Outlined from './Outlined';
import { playerApi } from './api';
import { hud } from './TopBar';
import { dimStyle, useDim } from './overlay';
import { MyMaid, fill, tx } from './maidKit';
import type { Screen } from './ScreenView';

export default function TrainPop({ m, stat, s, onClose, onGold, onDone }: { m: MyMaid; stat: string; s: Screen; onClose: () => void; onGold: () => void; onDone: () => void }) {
  const dim = useDim();
  const t = (k: string) => s.texts[k] ?? '';
  const f = s.styles?.fonts ?? {};
  const c = m.classes?.[stat];
  const [busy, setBusy] = useState(false);
  const [msg, setMsg] = useState('');
  const mins = Math.round((c?.hours ?? 0) * 60);                     // hours -> X 小時 Y 分
  const send = () => { if (busy) return; setBusy(true);
    playerApi(`/api/v1/player/maids/${m.id}/train`, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ stat }) })
      .then(() => { hud.refresh(); onDone(); }).catch((e) => setMsg((e as Error).message)).finally(() => setBusy(false)); };
  return <Pressable onPress={onClose} style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 150, alignItems: 'center', justifyContent: 'center' }}>
    <View pointerEvents="none" style={dimStyle(dim)} />
    <Pressable onPress={() => {}} style={{ width: '82%', alignItems: 'center', gap: 10, paddingVertical: 18, paddingHorizontal: 14, borderRadius: 14,
      backgroundColor: '#fbf6ea', borderColor: '#8b1a1a', borderWidth: 4 }}>
      <Text style={{ fontSize: 18, fontWeight: '800', color: '#3a2a1a', textAlign: 'center' }}>{fill(t('train_send'), { maid: tx(m.name), stat: t(stat), lv: m.level })}</Text>
      <View style={{ flexDirection: 'row', alignItems: 'center', gap: 8 }}>
        <Text style={{ fontSize: 16, color: '#3a2a1a', fontWeight: '700' }}>{t('train_fee')}</Text>
        <Outlined size={26} font={f.number} fill="#ffd34d" stroke="#321404" width={2} drop="#210d02">{`$${(c?.fee ?? 0).toLocaleString('en-US')}`}</Outlined>
        <Pressable onPress={onGold} style={{ width: 28, height: 28, borderRadius: 999, alignItems: 'center', justifyContent: 'center', backgroundColor: '#3a2a1a', borderWidth: 1.5, borderColor: '#c9a227' }}>
          <Text style={{ color: '#ffd36a', fontSize: 18, fontWeight: '900' }}>＋</Text></Pressable>
      </View>
      <Text style={{ fontSize: 16, color: '#3a2a1a' }}>{fill(t('train_time'), { h: Math.floor(mins / 60), m: mins % 60 })}</Text>
      <Text style={{ fontSize: 13, color: '#6b5a40' }}>{fill(t('train_left'), { n: c?.left ?? 0 })}</Text>
      {msg ? <Text style={{ color: '#c0392b', fontSize: 13, textAlign: 'center' }}>{msg}</Text> : null}
      <Pressable disabled={busy} onPress={send} style={{ marginTop: 4, alignSelf: 'stretch', paddingVertical: 10, borderRadius: 999, alignItems: 'center',
        backgroundColor: busy ? 'rgba(90,90,90,0.85)' : '#9f1d1d', borderColor: '#e3c26a', borderWidth: 2 }}>
        <Outlined size={22} font={f.button} fill="#fff9d2" stroke="#321404" width={2} drop="#210d02">{t('train_go')}</Outlined></Pressable>
    </Pressable>
  </Pressable>;
}

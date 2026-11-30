// 商店 (owner 11-29): 補給 and the ＋ by coins / gems open it. Blank for now: the "store" screen's title and a back arrow.
import { Pressable, Text, View } from 'react-native';
import ScreenView, { Screen, ScreenBox } from './ScreenView';

export default function Store({ onClose }: { onClose: () => void }) {
  const renderBox = (b: ScreenBox, s: Screen) => {
    if (b.id === 'title') return <Text adjustsFontSizeToFit numberOfLines={1} style={{ flex: 1, textAlign: 'center', color: '#ffe9b0', fontSize: 30, fontWeight: '900' }}>{s.texts.title}</Text>;
    if (b.id === 'back') return <Pressable onPress={onClose} style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}>{b.image ? null : <Text style={{ color: '#fff', fontSize: 28, fontWeight: '900' }}>←</Text>}</Pressable>;
    return undefined;
  };
  return <View style={{ position: 'absolute', top: 0, left: 0, right: 0, bottom: 0, zIndex: 200, backgroundColor: '#000' }}><ScreenView code="store" renderBox={renderBox} /></View>;
}

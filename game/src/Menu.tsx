// The wooden menu (owner 11-29: the planning doc's tabs live in the menu, not at the bottom): 主畫面, 我的女僕,
// 我的戰場, 介紹所, 更多. MenuPanel drops below the ☰ button; MenuButton is the same ☰ for the other pages (its
// picture is the home screen's "menu" slot, so a theme change reaches every page).
import { useEffect, useState } from 'react';
import { dimStyle, useDim } from './overlay';                        // overlay_rules.dim
import { Image, Pressable, Text, View } from 'react-native';
import { useRouter } from 'expo-router';
import { assetUrl, publicApi } from './api';
import { lang } from './i18n';
import type { Screen } from './ScreenView';

const ITEMS = [['/', 'home'], ['/maids', 'maids'], ['/battlefield', 'battlefield'], ['/friends', 'friends'],
  ['/estate', 'estate'],                                   // 我的莊園 (owner 12-02); text: home screen menu_estate
  ['/agency', 'agency'], ['/more', 'more']] as const;     // route, text key (home screen texts menu_<key>)

export function MenuPanel({ onClose, dot, texts }: { onClose: () => void; dot?: string | null; texts?: Record<string, string> }) {   // texts: the home screen's (admin-managed, 4 languages)
  const router = useRouter();
  const dim = useDim();                                              // owner 12-05: the same darkening for every pop-up
  return (
    <Pressable onPress={onClose} style={{ ...dimStyle(dim), zIndex: 300 }}>   {/* a tap outside closes it; the screen behind darker (overlay_rules.dim) */}
      <View style={{ position: 'absolute', top: '9%', right: '3%', width: 190, paddingVertical: 6, borderRadius: 12, backgroundColor: '#7a4a22',
                     borderWidth: 3, borderColor: '#e3b54a', shadowColor: '#000', shadowOpacity: 0.5, shadowRadius: 8 }}>   {/* wood plank, gold edge */}
        {ITEMS.map(([href, k], i) => (
          <Pressable key={href} onPress={() => { onClose(); router.push(href); }}
                     style={{ flexDirection: 'row', alignItems: 'center', paddingVertical: 11, paddingHorizontal: 16, borderTopWidth: i ? 1 : 0, borderTopColor: 'rgba(255,220,150,0.35)' }}>
            <Text style={{ flex: 1, color: '#fff3d6', fontSize: 17, fontWeight: '800', textShadowColor: '#2a1205', textShadowRadius: 3 }}>{texts?.[`menu_${k}`] ?? ''}</Text>
            {k === 'battlefield' && dot ? <Image source={{ uri: assetUrl(dot)! }} resizeMode="contain" style={{ width: 22, height: 22 }} /> : null}   {/* a letter is waiting */}
          </Pressable>))}
      </View>
    </Pressable>);
}

export function MenuButton() {                                       // the ☰ on 我的女僕 / 我的戰場 / 介紹所 / 更多
  const [pic, setPic] = useState<{ menu?: string | null; dot?: string | null; texts?: Record<string, string> }>({});
  const [open, setOpen] = useState(false);
  useEffect(() => {
    publicApi<Screen>(`/api/v1/screens/home?lang=${lang()}`).then((s) => setPic({
      menu: s.boxes.find((b) => b.id === 'menu')?.image, dot: s.boxes.find((b) => b.id === 'envelope_dot')?.image, texts: s.texts })).catch(() => {});
  }, []);
  return <>
    <Pressable onPress={() => setOpen(true)} style={{ position: 'absolute', top: 12, right: 12, width: 52, height: 52, zIndex: 200 }}>
      {pic.menu ? <Image source={{ uri: assetUrl(pic.menu)! }} resizeMode="contain" style={{ width: '100%', height: '100%' }} /> : <Text style={{ fontSize: 30 }}>☰</Text>}
    </Pressable>
    {open && <MenuPanel dot={pic.dot} texts={pic.texts} onClose={() => setOpen(false)} />}
  </>;
}

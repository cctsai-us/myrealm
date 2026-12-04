// Draws one game screen from GET /api/v1/screens/{code}: a 9:16 stage scaled to fit any device (letterboxed), each box
// placed by % of the stage; pictures resolved by the API (theme / era / game). Boxes the page owns are drawn by renderBox.
import { ReactNode, useEffect, useState } from 'react';
import { ActivityIndicator, Image, LayoutChangeEvent, StyleSheet, Text, View } from 'react-native';
import { assetUrl, publicApi } from './api';
import { listen } from './live';                                    // 即時推播 (owner 12-02): admin changed this screen / the theme
import { lang, t } from './i18n';
import { loadFontCss } from './fonts';
import type { AvatarStyle } from './Avatar';                       // owner 12-03: styles.avatar (the round player picture)

export type ScreenBox = { id: string; x: number; y: number; w: number; h: number; z: number; kind: string; image: string | null; fit: 'cover' | 'contain' | 'stretch'; source: string };
export type Screen = { code: string; theme?: string | null; boxes: ScreenBox[]; texts: Record<string, string>;
                       styles?: { font_css?: string; fonts?: Record<string, string>; bg_extra?: { top: number; bottom: number }; alerts?: unknown; blur_under_overlay?: number; avatar?: AvatarStyle } };   // fonts set on the admin site
type Props = { code: string; era?: string; renderBox?: (b: ScreenBox, s: Screen) => ReactNode; overlay?: ReactNode; onReady?: () => void;
               transparent?: boolean;   // drawn over another screen: no black, taps pass through empty areas
               fill?: boolean;   // the stage takes the whole screen height (owner 11-30: the battle screen, no empty bands on tall phones)
               top?: boolean };   // the stage at the top of the space, not centred (owner 11-30: no empty band above the top bar)

export default function ScreenView({ code, era, renderBox, overlay, onReady, transparent, fill, top }: Props) {
  const [s, setS] = useState<Screen | null>(null);
  const [err, setErr] = useState('');
  const [size, setSize] = useState({ w: 0, h: 0 });                  // the space we got
  useEffect(() => {
    const get = () => publicApi<Screen>(`/api/v1/screens/${code}?lang=${lang()}${era ? `&era=${era}` : ''}`)
      .then((x) => { loadFontCss(x.styles?.font_css); setS(x); if (!x.boxes.some((b) => b.id === 'background' && b.image)) onReady?.(); })   // nothing to wait for
      .catch((e) => { setErr(e.message); onReady?.(); });
    get();
    return listen('setting', (x) => { const k = String(x.key ?? '');   // reconnect: {} -> read again too
      if (!k || k === `screen.${code}` || k === 'theme_active' || k.startsWith('theme.')) get(); });
  }, [code, era]);
  const onLayout = (e: LayoutChangeEvent) => setSize({ w: e.nativeEvent.layout.width, h: e.nativeEvent.layout.height });
  const W = Math.min(size.w, (size.h * 9) / 16), H = fill ? size.h : (W * 16) / 9;  // the 9:16 stage inside it (fill: as tall as the screen)
  return (
    <View style={[st.root, transparent && { backgroundColor: 'transparent' }, top && { justifyContent: 'flex-start' }]} onLayout={onLayout} pointerEvents={transparent ? 'box-none' : 'auto'}>
      {!s && !err && <ActivityIndicator />}
      {err ? <Text style={st.err}>{t('error')}：{err}</Text> : null}
      {s && !transparent && W > 0 && s.styles?.bg_extra && (() => {     // tall background: the picture is taller than 9:16 (owner 11-29)
        const bg = s.boxes.find((b) => b.id === 'background' && b.image); if (!bg) return null;
        const e = s.styles.bg_extra;                                        // {top, bottom}: % of the 9:16 stage the picture adds above / below
        const y0 = top ? 0 : (size.h - H) / 2;                             // the stage's top edge (top: at the top, else centred)
        const top0 = y0 - H * e.top / 100;                                  // the picture's top edge on screen
        return <Image source={{ uri: assetUrl(bg.image)! }} resizeMode="stretch"
          style={{ position: 'absolute', left: (size.w - W) / 2, top: top0, width: W, height: H * (1 + (e.top + e.bottom) / 100) }} />;
      })()}
      {s && W > 0 && (
        <View style={{ width: W, height: H, overflow: 'hidden' }} pointerEvents={transparent ? 'box-none' : 'auto'}>
          {s.boxes.map((b) => {
            const own = renderBox?.(b, s);                            // the page draws this one (buttons, data)
            const box = { position: 'absolute' as const, left: (b.x / 100) * W, top: (b.y / 100) * H, width: (b.w / 100) * W, height: (b.h / 100) * H, zIndex: b.z };
            if (own !== undefined) return own === null ? null : <View key={b.id} style={box}>{own}</View>;
            if (!b.image || b.w === 0) return null;                   // nothing picked / a picture used elsewhere (symbols)
            return <Image key={b.id} source={{ uri: assetUrl(b.image)! }} resizeMode={b.fit} style={box}
                          onLoad={b.id === 'background' ? onReady : undefined} onError={b.id === 'background' ? onReady : undefined} />;
          })}
          {overlay}
        </View>)}
    </View>
  );
}
const st = StyleSheet.create({ root: { flex: 1, alignItems: 'center', justifyContent: 'center', backgroundColor: '#000' }, err: { color: '#fff' } });

// 世界地圖 native stand-in (owner 12-04): the phone version comes after the web one is proven.
import { Text, View } from 'react-native';                              // plain text
import { t } from '../i18n';                                           // "coming soon" in 4 languages
import type { Props } from './TaiwanMap.web';                          // same props as TaiwanMap.web.tsx (type only)
export type { Point } from './TaiwanMap.web';                          // the map's points, for estate.tsx
export default function TaiwanMap(_: Props) {                          // unused here
  return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Text>{t('soon')}</Text></View>;
}

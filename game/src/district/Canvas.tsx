// 商業區 native stand-in (owner 12-04): the phone Canvas (@react-three/native) comes after the web prototype is proven.
import { Text, View } from 'react-native';                              // plain text
import { t } from '../i18n';                                           // "coming soon" in 4 languages
import type { Props } from './Canvas.web';                             // same props as Canvas.web.tsx (type only)
export default function DistrictCanvas(_: Props) {                     // unused here
  return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Text>{t('soon')}</Text></View>;
}

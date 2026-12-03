// 我的莊園 (owner 12-02): placeholder until the 2.5D estate view (plan A) is built.
import { Text, View } from 'react-native';                 // plain text page
import { t } from '../src/i18n';                           // the app's own labels ("soon")
export default function Page() {                           // the /estate route
  return <View style={{ flex: 1, alignItems: 'center', justifyContent: 'center' }}><Text>{t('soon')}</Text></View>;   // 即將推出
}

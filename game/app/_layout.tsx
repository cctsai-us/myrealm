// The app shell: bottom tabs (planning doc: 主畫面, 我的女僕, 我的戰場, 介紹所, 更多), safe areas, four languages.
import { Tabs } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { t } from '../src/i18n';

export default function Layout() {
  return (
    <SafeAreaProvider>
      <Tabs screenOptions={{ headerShown: false, tabBarActiveTintColor: '#b91c1c' }}>
        <Tabs.Screen name="index" options={{ title: t('home') }} />
        <Tabs.Screen name="maids" options={{ title: t('maids') }} />
        <Tabs.Screen name="battlefield" options={{ title: t('battlefield') }} />
        <Tabs.Screen name="agency" options={{ title: t('agency') }} />
        <Tabs.Screen name="more" options={{ title: t('more') }} />
      </Tabs>
    </SafeAreaProvider>
  );
}

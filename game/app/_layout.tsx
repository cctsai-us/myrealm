// The app shell: bottom tabs (planning doc: 主畫面, 我的女僕, 我的戰場, 介紹所, 更多), safe areas, four languages.
import { Tabs } from 'expo-router';
import { SafeAreaProvider } from 'react-native-safe-area-context';
import { t } from '../src/i18n';
import TopBar from '../src/TopBar';                                 // owner 11-30: coins, gems, envelope, ☰ on every screen

export default function Layout() {
  return (
    <SafeAreaProvider>
      <Tabs screenOptions={{ headerShown: false, tabBarStyle: { display: 'none' } }}>   {/* owner 11-29: the tabs live in the ☰ menu (src/Menu.tsx) */}
        <Tabs.Screen name="index" options={{ title: t('home') }} />
        <Tabs.Screen name="maids" options={{ title: t('maids') }} />
        <Tabs.Screen name="battlefield" options={{ title: t('battlefield') }} />
        <Tabs.Screen name="friends" />                                 {/* 好友 (owner 12-02); its words come from the "friends" screen */}
        <Tabs.Screen name="estate" />                                  {/* 我的莊園 (owner 12-02); words from the screens API */}
        <Tabs.Screen name="agency" options={{ title: t('agency') }} />
        <Tabs.Screen name="more" options={{ title: t('more') }} />
      </Tabs>
      <TopBar />
    </SafeAreaProvider>
  );
}

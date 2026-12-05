// Four languages (zh-TW first). Screen texts come from the API; these are only the app's own labels.
const L = {
  zh_tw: { district_no_view: '這個都市的 3D 參數還沒設定', district_vacant: '招租中', district_all: '全部', district_back: '返回', district_center: '中心', district_highrise: '高樓', district_shop: '店面', home: '主畫面', maids: '我的女僕', battlefield: '我的戰場', agency: '介紹所', more: '更多', soon: '即將推出', spinning: '轉動中…', error: '連線失敗' },
  zh_cn: { district_no_view: '这个都市的 3D 参数还没设定', district_vacant: '招租中', district_all: '全部', district_back: '返回', district_center: '中心', district_highrise: '高楼', district_shop: '店面', home: '主画面', maids: '我的女仆', battlefield: '我的战场', agency: '介绍所', more: '更多', soon: '即将推出', spinning: '转动中…', error: '连接失败' },
  en: { district_no_view: "This metro's 3D settings are not set yet", district_vacant: 'FOR LEASE', district_all: 'All', district_back: 'Back', district_center: 'Center', district_highrise: 'High-rise', district_shop: 'Shop', home: 'Home', maids: 'My maids', battlefield: 'Battlefield', agency: 'Agency', more: 'More', soon: 'Coming soon', spinning: 'Spinning…', error: 'Connection failed' },
  ja: { district_no_view: 'この都市の 3D 設定はまだありません', district_vacant: 'テナント募集', district_all: 'すべて', district_back: '戻る', district_center: '中心', district_highrise: '高層ビル', district_shop: '店舗', home: 'ホーム', maids: 'メイド', battlefield: '戦場', agency: '紹介所', more: 'その他', soon: '近日公開', spinning: '回転中…', error: '接続エラー' },
};
export type Lang = keyof typeof L;
export function lang(): Lang {                                       // owner 11-29: the language will be a player setting;
  return 'zh_tw';                                                    // until then always 繁體中文 (not the phone's language)
}
export const t = (k: keyof typeof L.zh_tw) => L[lang()][k];

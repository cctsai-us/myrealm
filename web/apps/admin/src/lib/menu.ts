// The admin menu (owner-approved), shared by the side menu and the breadcrumbs (owner 12-03: one source).
export type Node = { key: string; href: string; children?: Node[] };   // every node has a page now (groups: MenuIndex)
export const MENU: Node[] = [
  { key: 'assets', href: '/assets' },                                // 素材審核
  { key: 'eras', href: '/eras' },                                    // 時代: the only era menu (list, import, edit)
  { key: 'battle', href: '/battle' },                                // 對戰: rules, rewards and odds, simulator, fights (12-01)
  { key: 'media', href: '/media' },                                  // 素材庫: media pool (11-29)
  { key: 'players', href: '/players' },                              // 玩家: list, then details (11-29)
  { key: 'renders', href: '/renders' },                              // 最近產圖: every generated picture + where it belongs (12-01)
  { key: 'game', href: '/game', children: [                          // 遊戲 (owner 12-03): its page lists its children
    { key: 'screens', href: '/screens' },                            // 遊戲畫面: every game screen (11-29; under 遊戲 owner 12-04)
    { key: 'sim', href: '/game/sim' },                               // SIM: e2e / sim reports, each its own page (owner 12-04)
    { key: 'rules', href: '/game/rules', children: [                 // 規則: every rule page, then each one
      { key: 'slot', href: '/slot' },                                // 拉霸機: symbols, paytable, spins, odds
      { key: 'econ_sim', href: '/econ-sim' },                        // 經濟模擬: player types against the rules
      { key: 'stats', href: '/game/rules/stats' },                   // 角色屬性: stat ranges, stamina, training, wages (owner 12-03)
      { key: 'fees', href: '/game/rules/fees' },                     // 費用: fee formulas, rewards, raids (owner 12-03)
      { key: 'npc', href: '/game/rules/npc' },                       // NPC: character stats by rule, NPC players (owner 12-03)
      { key: 'level', href: '/game/rules/level' } ] },               // 玩家等級: xp per action / result, the level curve (owner 12-04)
    { key: 'merch', href: '/game/merch', children: [                 // 商城: items for sale
      { key: 'accounting', href: '/game/merch/accounting' },          // 帳務: orders and their status
      { key: 'books', href: '/game/merch/books' } ] } ] },             // 帳本: bank / player / maid books, 對帳 (owner 12-04)
  { key: 'my_estates', href: '/estates', children: [                 // 我的莊園 (owner 12-02)
    { key: 'metros', href: '/estates/metros' },                      // 都市管理: metros x landmarks
    { key: 'metro_view', href: '/estates/metro-view' } ] },          // Metros: one 選用 metro's 3D params, from a dropdown (owner 12-04)
  { key: 'system', href: '/system', children: [                      // 系統 (owner 12-01)
    { key: 'game_settings', href: '/system/settings' },              // 遊戲設定: game.setting editor
    { key: 'status', href: '/system/status' },                       // 狀態: GPU cards, running jobs, queue
    { key: 'reports', href: '/system/reports', children: [           // 報表 (owner 12-04)
      { key: 'image_gen', href: '/system/reports/image-gen' } ] },   // 產圖: script/image_round.py reports, one every 10 min
    { key: 'schemas', href: '/system/schemas' } ] },                 // 資料範本: read-only templates (owner 12-03)
];

export function trail(path: string, nodes: Node[] = MENU): Node[] {  // the menu path to the page at `path` (longest match)
  let best: Node[] = [];
  for (const n of nodes) {
    const sub = n.children ? trail(path, n.children) : [];           // deeper first: /game/merch/accounting beats /game/merch
    const here = path === n.href || path.startsWith(n.href + '/') ? [n] : [];   // this node's page, or a page under it
    const t = sub.length ? [n, ...sub] : here;
    if (t.length > best.length || (t.length === best.length && (t.at(-1)?.href.length ?? 0) > (best.at(-1)?.href.length ?? 0))) best = t;
  }
  return best;
}

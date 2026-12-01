# 提案：時代 → 角色審核頁（歷史人物｜人物女僕｜一般女僕）

狀態：等 owner go。不需要 migration，也不需要重啟（dev API、admin 都會自動重新載入）。
路徑：`/zh-TW/eras/honnoji_1582/review`

## 畫面
- 上方：玩家下拉選單（預設 super player）。只影響兩個女僕分頁，歷史人物和玩家無關。
- 3 個分頁：歷史人物｜人物女僕｜一般女僕，各自顯示（待審張數）。篩選可選「全部／只看待審」。
- 列表每列一個角色：名字、張數 X(y)（總數，待審數），以及每張圖的縮圖和狀態小標。
  縮圖依 variant 排序：主圖、stand_-45、stand_0、stand_45、fight_…。
- 點縮圖：開 `MaidGallery` 大圖彈窗。右上角按鈕：
  - 核准：pending 或 rejected 的圖才顯示。
  - 退回：pending 或 approved 的圖才顯示。
  - 刪除：approved 的圖不顯示，因為 API 規定已核准的不能刪，要先退回。刪除前在彈窗裡再按一次「確定刪除」。
  - 重產：這張圖的角色和角度再排一張新的。舊圖保留，新圖是 pending。
- 核准、退回、刪除用現有 API：`POST /assets/{id}/approve`、`POST /assets/{id}/reject`、`DELETE /assets/{id}`。

## 重產的範圍
- 歷史人物：同一位人物、同一個角度，產 1 張（`era_figure.render`，yaws=[這張的角度]）。
- 女僕主圖（variant 是空的）：用現有的「重畫」（`outfit_render.era_maids` 帶 maid_id），產 1 張。
- 女僕姿勢圖（例如 stand_45）：用現有的 `outfit_render.poses`。它會把整組角度都重產（例如 3 張），這是現有 API 的行為。

## 檔案
```
backend/model/maid.py                   改：MaidRepo.of_era(player_id, era_id)
backend/model/asset.py                  改：AssetRepo.of_owners(maid_ids, figure_codes)
backend/controller/era_review.py        改：roster(db, code, tab, player_id)
backend/controller/era_figure.py        改：regen(db, code, asset_id, player_id)
backend/router/era.py                   改：GET /eras/{code}/review/{tab}、POST /eras/{code}/review/regen
web/apps/admin/src/components/MaidGallery.tsx        改：可選的「刪除」「重產」按鈕
web/apps/admin/src/app/[locale]/eras/[code]/review/page.tsx   新增
web/apps/admin/src/app/[locale]/eras/[code]/page.tsx          改：加「角色審核」連結
web/apps/admin/src/app/[locale]/eras/page.tsx                 改：時代列表每列加「角色」按鈕（owner 11-30）
web/apps/admin/src/i18n/locales/{zh-TW,en,ja,zh-CN}.json      改：eraReview.* 文字
doc/admin_managed.md                                          改：補上這頁
```

### backend/model/maid.py（MaidRepo 內，放在 has_figure_maid 後）
```python
    def of_era(self, player_id: uuid.UUID, era_id: uuid.UUID) -> list[Maid]:
        """One player's maids of one era (regular + figure maids), oldest first (owner 11-30: era review page)."""
        q = select(Maid).where(Maid.player_id == player_id, Maid.era_id == era_id).order_by(Maid.created_at)   # this player + era
        return list(self.db.scalars(q))                              # rows
```

### backend/model/asset.py（AssetRepo 內，放在 of_maid 後）
```python
    def of_owners(self, maid_ids: list[uuid.UUID], figure_codes: list[str]) -> list[Asset]:
        """Every picture (any status) of these maids or these era figures, newest first (era review page)."""
        conds = []                                                   # OR of the owners given
        if maid_ids:
            conds.append(Asset.maid_id.in_(maid_ids))                # maids' pictures
        if figure_codes:
            conds.append(Asset.figure_code.in_(figure_codes))        # figures' pictures (0034)
        if not conds:                                                # nobody: nothing to read
            return []
        q = select(Asset).where(or_(*conds), Asset.kind.in_(("full_body", "figure"))).order_by(Asset.created_at.desc())
        return list(self.db.scalars(q))                              # rows
```
（import 加 `or_`：`from sqlalchemy import ..., or_`）

### backend/controller/era_review.py（新增函式，import 加 `from controller import player`、`from model.asset import AssetRepo`、`from model.era import Era, EraRepo`、`from model.maid import MaidRepo`）
```python
TABS = ("figure", "figure_maid", "maid")                             # 歷史人物 / 人物女僕 / 一般女僕 (owner 11-30)


def _pic(a) -> dict:                                                 # one picture for the list
    return {"id": str(a.id), "variant": a.variant, "status": a.status, "created_at": a.created_at}


def roster(db, code: str, tab: str, player_id: uuid.UUID | None) -> dict:
    """The era's characters of one tab with every picture: {rows: [{id, name, pics}], pending: {tab: n}}."""
    if tab not in TABS:
        raise AppError(400, "review.bad_tab", "分頁只能是 figure、figure_maid、maid")
    era_row = EraRepo(db).by_code(Era, code)                         # the era must exist
    if era_row is None:
        raise AppError(404, "era.not_found", "沒有這個時代")
    _, d = _load(code)                                               # era.json (names of figures)
    figs = {f["id"]: f for f in (d.get("universe") or {}).get("figure") or []}   # id -> figure
    pid = player.get(db, player_id, active=True).id                  # None: the super player
    maids = MaidRepo(db).of_era(pid, era_row.id)                     # this player's era maids
    pics = AssetRepo(db).of_owners([m.id for m in maids], list(figs))   # every picture of all three tabs
    by = {}                                                          # owner key -> pictures
    for a in pics:
        by.setdefault(a.figure_code or str(a.maid_id), []).append(a)
    def name(n: dict) -> str:                                        # zh_tw name, else any
        return (n or {}).get("zh_tw") or next(iter((n or {}).values()), "")
    groups = {                                                       # tab -> [(key, name)]
        "figure": [(fid, name(f.get("name"))) for fid, f in figs.items()],
        "figure_maid": [(str(m.id), name((m.data or {}).get("name"))) for m in maids if m.figure_id],
        "maid": [(str(m.id), name((m.data or {}).get("name"))) for m in maids if not m.figure_id],
    }
    pending = {t: sum(1 for k, _ in g for a in by.get(k, []) if a.status == "pending") for t, g in groups.items()}
    rows = [{"id": k, "name": n, "pics": [_pic(a) for a in by.get(k, [])]} for k, n in groups[tab]]
    return {"rows": rows, "pending": pending, "player_id": str(pid)}
```

### backend/controller/era_figure.py（新增；import 加 `import uuid`、`from controller import asset, outfit_render`、`from model.asset import AssetRepo`）
```python
def regen(db, era_code: str, asset_id: uuid.UUID, player_id: uuid.UUID | None) -> dict:
    """Draw this picture's character and angle again (owner 11-30); the old picture stays."""
    a = AssetRepo(db).get(asset_id)                                  # the picture clicked
    if a is None:
        raise AppError(404, "asset.not_found", "沒有這個素材")
    v = a.variant or ""                                              # e.g. stand_45; "" = main picture
    if a.figure_code:                                                # era figure: same figure, same angle
        yaw = int(v.rsplit("_", 1)[1]) if "_" in v else None         # stand_-45 -> -45
        return render(db, era_code, [a.figure_code], [yaw] if yaw is not None else None, None)
    if a.maid_id and not v:                                          # maid main picture: the existing "draw again"
        return outfit_render.era_maids(db, era_code, player_id, None, None, a.maid_id)
    if a.maid_id:                                                    # maid pose picture: her pose set again (all angles)
        return outfit_render.poses(db, [a.maid_id], v.rsplit("_", 1)[0], player_id, a.outfit_code, False)
    raise AppError(400, "review.no_owner", "這張圖不屬於人物或女僕")
```

### backend/router/era.py
```python
class RegenIn(BaseModel):                                            # POST /admin/eras/{code}/review/regen
    asset_id: uuid.UUID                                              # the picture to draw again
    player_id: uuid.UUID | None = None                               # maids: whose; None = the super player


@admin_router.get("/eras/{code}/review/{tab}")                       # 角色審核: one tab's characters + pictures
def review_roster(code: str, tab: Literal["figure", "figure_maid", "maid"], player_id: uuid.UUID | None = Query(None),
                  db: Session = Depends(get_db)) -> dict:
    return era_review.roster(db, code, tab, player_id)               # HTTP only


@admin_router.post("/eras/{code}/review/regen")                      # draw one picture's character + angle again
def review_regen(code: str, body: RegenIn, db: Session = Depends(get_db)) -> dict:
    return era_figure.regen(db, code, body.asset_id, body.player_id)  # {queued: [...]}
```

### web/apps/admin/src/components/MaidGallery.tsx（新增兩個可選 props；沒給就和現在一樣）
```tsx
  onDelete?: (id: string) => void;                                   // shown for non-approved pictures when given
  onRegen?: (id: string) => void;                                    // shown when given
  labels: { approve: string; reject: string; del?: string; confirmDel?: string; regen?: string };
```
右上角按鈕區加：
```tsx
              {onRegen && (
                <button type="button" onClick={() => onRegen(cur.id)}
                        className="rounded bg-sky-600 px-3 py-1.5 text-sm text-white shadow">{labels.regen}</button>)}
              {onDelete && cur.status !== 'approved' && (                // the API refuses approved pictures
                <button type="button" onClick={() => (sure === cur.id ? onDelete(cur.id) : setSure(cur.id))}   // second click deletes
                        className="rounded bg-slate-700 px-3 py-1.5 text-sm text-white shadow">
                  {sure === cur.id ? labels.confirmDel : labels.del}</button>)}
```
（`const [sure, setSure] = useState('')`：第一次按顯示「確定刪除」，第二次按才刪。換圖時 `setSure('')`。）

### web/apps/admin/src/app/[locale]/eras/[code]/review/page.tsx（新增）
```tsx
'use client';
// 角色審核 (owner 11-30): one era's 歷史人物 / 人物女僕 / 一般女僕 of a chosen player; thumbnails; click = MaidGallery
// with approve / reject / delete / re-generate.
import { useCallback, useEffect, useState } from 'react';            // state
import { useParams } from 'next/navigation';                         // [code]
import { useTranslations } from 'next-intl';                         // labels
import { api } from '@/lib/api';                                     // same-origin admin API
import Breadcrumbs from '@/components/Breadcrumbs';                  // 後台 › 時代 › <era> › 角色審核
import MaidGallery from '@/components/MaidGallery';                  // the pop-up

type Pic = { id: string; variant: string | null; status: string; created_at: number };
type Row = { id: string; name: string; pics: Pic[] };
type Data = { rows: Row[]; pending: Record<string, number>; player_id: string };
type Player = { id: string; display_name: string };
const TABS = ['figure', 'figure_maid', 'maid'] as const;             // the three tabs
const BADGE: Record<string, string> = { approved: 'bg-emerald-600', pending: 'bg-amber-500', rejected: 'bg-rose-600' };
const order = (v: string | null) => (v === null ? '' : v);           // main picture first, then by variant name

export default function EraReview() {
  const { code } = useParams<{ code: string }>();                    // e.g. honnoji_1582
  const t = useTranslations('eraReview');                            // texts of this page
  const [tab, setTab] = useState<(typeof TABS)[number]>('figure');   // open tab
  const [players, setPlayers] = useState<Player[]>([]);              // dropdown
  const [pid, setPid] = useState('');                                // '' = the super player
  const [onlyPending, setOnlyPending] = useState(false);             // filter
  const [d, setD] = useState<Data | null>(null);                     // this tab
  const [open, setOpen] = useState<{ row: Row; start: number } | null>(null);   // pop-up
  const [msg, setMsg] = useState('');                                // last result / error
  useEffect(() => { api<{ players: Player[] }>('/players?limit=200').then((r) => setPlayers(r.players)).catch(() => {}); }, []);
  const load = useCallback(() => {                                   // read the tab
    api<Data>(`/eras/${code}/review/${tab}${pid ? `?player_id=${pid}` : ''}`).then(setD).catch((e) => setMsg(e.message));
  }, [code, tab, pid]);
  useEffect(load, [load]);
  const pics = (r: Row) => [...r.pics].sort((a, b) => order(a.variant).localeCompare(order(b.variant)) || b.created_at - a.created_at)
    .filter((p) => !onlyPending || p.status === 'pending');          // shown pictures of one row
  const act = async (fn: () => Promise<unknown>, done: string) => {  // one button: call, report, reload
    try { await fn(); setMsg(done); load(); } catch (e) { setMsg((e as Error).message); }
  };
  const review = (id: string, a: 'approve' | 'reject') => act(() => api(`/assets/${id}/${a}`, { method: 'POST', body: '{}' }), t(a === 'approve' ? 'approved' : 'rejected'));
  const del = (id: string) => act(() => api(`/assets/${id}`, { method: 'DELETE' }), t('deleted'));
  const regen = (id: string) => act(() => api(`/eras/${code}/review/regen`, { method: 'POST',
    body: JSON.stringify({ asset_id: id, player_id: pid || null }) }), t('queued'));
  return (
    <div className="flex flex-col gap-3 p-4">
      <Breadcrumbs items={[{ label: t('eras'), href: '/eras' }, { label: code, href: `/eras/${code}` }, { label: t('title') }]} />
      <div className="flex flex-wrap items-center gap-3">            {/* player + filter */}
        <label htmlFor="player">{t('player')}</label>
        <select id="player" value={pid} onChange={(e) => setPid(e.target.value)} className="rounded border px-2 py-1">
          <option value="">{t('super')}</option>
          {players.map((p) => <option key={p.id} value={p.id}>{p.display_name}</option>)}
        </select>
        <label className="flex items-center gap-1"><input id="pending" type="checkbox" checked={onlyPending}
          onChange={(e) => setOnlyPending(e.target.checked)} />{t('onlyPending')}</label>
        {msg && <span className="text-sm text-slate-600">{msg}</span>}
      </div>
      <div className="flex gap-2 border-b">                          {/* tabs with pending counts */}
        {TABS.map((k) => (
          <button key={k} type="button" onClick={() => setTab(k)}
                  className={`px-3 py-2 ${tab === k ? 'border-b-2 border-sky-600 font-bold' : ''}`}>
            {t(`tab.${k}`)}（{d?.pending[k] ?? 0}）</button>))}
      </div>
      <table className="w-fit bg-white text-sm">
        <tbody>
          {(d?.rows ?? []).map((r) => {
            const ps = pics(r);                                      // this row's shown pictures
            const pend = r.pics.filter((p) => p.status === 'pending').length;
            return (
              <tr key={r.id} className="border-b align-top">
                <td className="whitespace-nowrap p-2 font-bold">{r.name}<div className="font-normal text-slate-500">{r.pics.length}({pend})</div></td>
                <td className="p-2">
                  <div className="flex flex-wrap gap-2">
                    {ps.length === 0 && <span className="text-slate-400">{t('none')}</span>}
                    {ps.map((p, i) => (
                      <button key={p.id} type="button" onClick={() => setOpen({ row: { ...r, pics: ps }, start: i })}
                              className="relative h-32 w-20 overflow-hidden rounded border">
                        <img src={`/api/v1/admin/assets/${p.id}/file`} alt="" loading="lazy" className="h-full w-full object-cover object-top" />
                        <span className={`absolute left-0 right-0 top-0 text-[10px] text-white ${BADGE[p.status] ?? 'bg-slate-500'}`}>{t(`status.${p.status}`)}</span>
                        <span className="absolute bottom-0 left-0 right-0 bg-black/50 text-[10px] text-white">{p.variant ?? t('main')}</span>
                      </button>))}
                  </div>
                </td>
              </tr>);
          })}
        </tbody>
      </table>
      {open && (
        <MaidGallery items={open.row.pics.map((p) => ({ id: p.id, status: p.status }))} start={open.start} title={open.row.name}
                     labels={{ approve: t('approve'), reject: t('reject'), del: t('delete'), confirmDel: t('confirmDelete'), regen: t('regen') }}
                     onReview={(id, a) => { review(id, a); setOpen(null); }}
                     onDelete={(id) => { del(id); setOpen(null); }}
                     onRegen={(id) => { regen(id); }}
                     onClose={() => setOpen(null)} />)}
    </div>
  );
}
```

### web/apps/admin/src/app/[locale]/eras/[code]/page.tsx（Breadcrumbs 下一行）
```tsx
      <Link href={`/${locale}/eras/${code}/review`} className="text-sky-700 underline">{t('review')}</Link>   {/* 角色審核 (owner 11-30) */}
```

### web/apps/admin/src/app/[locale]/eras/page.tsx（每列「編輯」按鈕旁，同一格）
```tsx
              <td className="flex gap-2 p-2"><Link href={`/${locale}/eras/${e.code}`}
                  className="rounded border px-3 py-1 hover:bg-slate-100">{t('edit')}</Link>
                <Link href={`/${locale}/eras/${e.code}/review`}            // 角色審核 of this era (owner 11-30)
                  className="rounded border px-3 py-1 hover:bg-slate-100">{t('chars')}</Link></td>
```
語系 `eras.chars`：zh-TW「角色」、en "Characters"、ja「キャラクター」、zh-CN「角色」。

### 語系（zh-TW；en、ja、zh-CN 同樣的鍵）
```json
"eraDetail": { "review": "角色審核" },
"eraReview": { "title": "角色審核", "eras": "時代", "player": "玩家", "super": "Super（管理者）",
  "onlyPending": "只看待審", "none": "還沒有圖", "main": "主圖",
  "tab": { "figure": "歷史人物", "figure_maid": "人物女僕", "maid": "一般女僕" },
  "status": { "pending": "待審", "approved": "核准", "rejected": "退回" },
  "approve": "核准", "reject": "退回", "delete": "刪除", "confirmDelete": "確定刪除", "regen": "重產",
  "approved": "已核准", "rejected": "已退回", "deleted": "已刪除", "queued": "已排入重產" }
```

## 測試（go 之後）
透過真的 dev 網域 `mymaid-admin-dev1.yoii.ai`：
1. 三個分頁都打開，切換玩家，各看一次。
2. 對信長 v2 以外的一張 pending 圖按核准，再按退回。
3. 刪除：只用我自己產、而且已經退回的圖測。
4. 重產：只按 1 次，確認佇列多 1 個工作。
每一步都讀 DB 確認狀態。

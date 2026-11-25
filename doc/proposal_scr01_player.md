# 提案（第二步：完整程式碼）：MINI App 首頁改成播放開場畫面 1（2026-11-24，等老闆說「可以」才寫入）

老闆已決定：
- 「繼續」「略過序章」顯示，但按了沒有反應（c），因為 scr02、scr03-1 還沒做。
- 圖片現在放本機，之後搬到 AWS S3／Cloudflare。

## 0. 素材網址：之後搬家只改設定

- 程式裡所有素材網址都是 `<MEDIA>/opening/<畫面>/<檔名>`。
- `MEDIA` 讀 `NEXT_PUBLIC_MEDIA_BASE`；沒設定時用 `/media`，也就是本機。
- 本機：`web/apps/maid/public/media/opening/scr01` 是捷徑（symlink），指向 `screens/opening/scr01/final`。不複製檔案，只有 `final/` 對外。
  注意：1728×3744 母版和成品放在同一個 `final/` 裡，所以也讀得到。`candidates/` 讀不到。
- 搬到 S3 之後：
  1. 把 `final/` 上傳到 `opening/scr01/`；
  2. 在 envs 設 `NEXT_PUBLIC_MEDIA_BASE=https://<CDN 網址>/media`；
  3. 由老闆重啟 web。
  程式不用改。若要用 CloudFront 簽名網址，需要後端另外發 cookie，到時候另外提案。

## 1. 檔案

| 檔案 | 動作 |
|---|---|
| `web/apps/maid/public/media/opening/scr01` | 新增捷徑 → `../../../../../../screens/opening/scr01/final` |
| `web/apps/maid/src/lib/storyboard.ts` | 新增：JSON 型別、網址、讀檔 |
| `web/apps/maid/src/components/Opening.tsx` | 新增：播放器 |
| `web/apps/maid/src/app/[locale]/page.tsx` | 修改：播放畫面 1，登入改在背景進行 |
| `web/apps/maid/src/app/globals.css` | 修改：加上燈的呼吸動畫 |
| `web/apps/maid/src/i18n/locales/{zh-TW,en}.json` | 修改：拿掉 `home`（歡迎字樣已經不用） |

## 2. 播放規則（全部照 `s01_storyboard.json`，程式裡不寫任何文字或秒數）

- 每張分鏡停 `duration_ms`。
- 旁白：
  - 分鏡出現時淡入（`fade_in_ms`）；
  - 有 `transition_out` 的分鏡，在結束前 `fade_out_ms` 淡出；
  - 最後一張分鏡的旁白留著，不淡出。
- 霧過場（`transition_out.duration_ms` 分成兩半）：
  - 前一半：`fog` 的三層霧從兩側飄進來，蓋住畫面；
  - 後一半：霧散開，同時下一張分鏡交叉淡入。
- `overlays` 裡的 `breathe`：不透明度在 `min` 和 `max` 之間來回，一個循環 `period_ms`，只在該張分鏡顯示。
- `end`：最後一張停滿 `duration_ms` 後出現主按鈕（`end.button`）。
- `skip`：右上角一開始就顯示（`skip.label`）。
- 兩個按鈕都照 (c)：按了沒有反應。
- 規格裡主按鈕離底 34 pt、旁白框離底 24 pt，兩者會重疊。
  做法：主按鈕出現時，旁白框往上移到主按鈕上方 12 pt。
- 字型：先用 CSS 寫 `'Noto Serif TC', serif`，手機上有這個字型就用它，沒有就用系統的襯線字型。不從 Google 下載字型。
- 播放總長：5 張 × 3000 ms ＋ 4 次霧 × 800 ms ＝ 18.2 秒，之後停在最後一張，燈持續呼吸。

## 3. 程式碼

### `src/lib/storyboard.ts`（新增）
```ts
// Opening-screen storyboards: each screen's final/ folder ships one *_storyboard.json (screens/opening/<screen>/final).
export const MEDIA = (process.env.NEXT_PUBLIC_MEDIA_BASE || '/media').replace(/\/+$/, ''); // local now, S3/CDN URL later

export type Caption = {                                              // one narration box
  text: string;                                                      // the line shown
  style: string;                                                     // 'narration' (no speaker name)
  position: string;                                                  // 'bottom' (the shared box)
  page: string;                                                      // '1/3', shown top-right of the box
  fade_in_ms: number;                                                // fade in when the frame appears
  fade_out_ms: number;                                               // fade out before the fog comes
};
export type Overlay = { image: string; effect: string; min: number; max: number; period_ms: number }; // e.g. the last lamp
export type Transition = { type: string; duration_ms: number; fog: string[] };   // fog in, swap, fog out
export type Frame = {                                                // one still storyboard frame
  id: string;                                                        // 'kf1'
  image: string;                                                     // 860x1860 webp
  duration_ms: number;                                               // how long it stays
  caption: Caption | null;                                           // null: no narration on this frame
  transition_out?: Transition;                                       // absent on the last frame
  overlays?: Overlay[];                                              // layers drawn over this frame only
  end?: { button: string; next: string };                            // main button after the last frame
};
export type Storyboard = {                                           // the whole screen
  screen: string;                                                    // 'scr01'
  title: string;                                                     // '序章'
  size: { width: number; height: number };                           // image size (860x1860)
  camera: string;                                                    // 'fixed': never zoom or pan
  frames: Frame[];                                                   // played in order
  skip?: { label: string; next: string };                            // top-right skip button
};

/** URL of one file of a screen (local /media/... now, the CDN later). */
export function screenUrl(screen: string, file: string): string {
  return `${MEDIA}/opening/${screen}/${encodeURIComponent(file)}`;   // file names are plain ASCII today
}

/** The screen's storyboard JSON; no cache so an edited JSON shows on the next open. */
export async function loadStoryboard(screen: string, file: string): Promise<Storyboard> {
  const r = await fetch(screenUrl(screen, file), { cache: 'no-store' });   // always the current JSON
  if (!r.ok) throw new Error(`${file}: HTTP ${r.status}`);           // missing file -> shown as an error line
  return (await r.json()) as Storyboard;                             // trusted: our own file
}
```

### `src/components/Opening.tsx`（新增）
```tsx
'use client';                                                        // timers and images: browser only
import { useEffect, useRef, useState } from 'react';
import { loadStoryboard, screenUrl, type Storyboard } from '@/lib/storyboard';

type Fog = { files: string[]; half: number; on: boolean };           // the fog now drawn: files, half duration, covering?

export default function Opening({ screen, file }: { screen: string; file: string }) {
  const [sb, setSb] = useState<Storyboard | null>(null);             // the storyboard once loaded
  const [err, setErr] = useState<string | null>(null);               // load error, shown as one line
  const [i, setI] = useState(0);                                     // current frame index
  const [captionOn, setCaptionOn] = useState(false);                 // narration box visible?
  const [fog, setFog] = useState<Fog | null>(null);                  // fog layers during a transition
  const [ended, setEnded] = useState(false);                         // last frame done: main button shown
  const enterDelay = useRef(0);                                      // ms the fog still needs to clear on frame entry

  useEffect(() => {                                                  // load the JSON once per screen
    loadStoryboard(screen, file).then(setSb).catch((e) => setErr(String(e?.message ?? e)));
  }, [screen, file]);

  useEffect(() => {                                                  // preload every image so swaps never flash
    if (!sb) return;                                                 // nothing yet
    const files = new Set<string>();                                 // each file once
    for (const f of sb.frames) {                                     // frames, their fog and overlays
      files.add(f.image);
      f.transition_out?.fog.forEach((x) => files.add(x));
      f.overlays?.forEach((o) => files.add(o.image));
    }
    files.forEach((x) => { const im = new Image(); im.src = screenUrl(screen, x); });   // browser cache warms
  }, [sb, screen]);

  useEffect(() => {                                                  // the timeline of frame i
    if (!sb) return;                                                 // wait for the JSON
    const f = sb.frames[i];                                          // this frame
    const t: number[] = [];                                          // timers, cleared if the effect re-runs
    const at = (ms: number, fn: () => void) => t.push(window.setTimeout(fn, ms));   // schedule helper
    const d0 = enterDelay.current;                                   // fog from the previous frame still clearing
    at(d0, () => { setFog(null); if (f.caption) setCaptionOn(true); });   // fog gone: narration fades in
    const tr = f.transition_out;                                     // fog to the next frame, if any
    if (tr && i + 1 < sb.frames.length) {                            // not the last frame
      const half = tr.duration_ms / 2;                               // fog in / fog out halves
      if (f.caption) at(d0 + f.duration_ms - f.caption.fade_out_ms, () => setCaptionOn(false));   // narration out first
      at(d0 + f.duration_ms, () => setFog({ files: tr.fog, half, on: false }));   // fog mounted clear, off to the sides
      at(d0 + f.duration_ms + 30, () => setFog({ files: tr.fog, half, on: true }));   // next paint: drifts in and covers
      at(d0 + f.duration_ms + 30 + half, () => {                     // covered: swap to the next frame
        enterDelay.current = half;                                   // next frame waits for the fog to clear
        setFog({ files: tr.fog, half, on: false });                  // fog drifts out
        setI(i + 1);                                                 // next frame (cross-fades under the fog)
      });
    } else {
      at(d0 + f.duration_ms, () => setEnded(true));                  // last frame: show the main button
    }
    return () => t.forEach((x) => window.clearTimeout(x));           // unmount or re-run: stop timers
  }, [sb, i]);

  if (err) return <main className="fixed inset-0 bg-black p-6 text-sm text-[#E7B8C6]">{err}</main>;   // load failed
  if (!sb) return <main className="fixed inset-0 bg-black" />;       // loading: plain black, no text
  const f = sb.frames[i];                                            // current frame
  const cap = f.caption ?? lastCaption(sb, i);                       // keep the old text while it fades out
  const swapMs = fog?.half ?? 400;                                   // cross-fade length = half the fog
  return (
    <main className="fixed inset-0 overflow-hidden bg-black select-none">   {/* everything below LINE's header */}
      {sb.frames.map((fr, k) => (                                    // all frames stacked; only frame i is opaque
        <img key={fr.id} src={screenUrl(screen, fr.image)} alt=""
             className="absolute inset-0 h-full w-full object-cover object-center"   // crop edges (8% bleed)
             style={{ opacity: k === i ? 1 : 0, transition: `opacity ${swapMs}ms ease-in-out` }} />
      ))}
      {sb.frames.map((fr, k) => fr.overlays?.map((o) => (            // overlays of each frame, shown on it only
        <img key={`${fr.id}-${o.image}`} src={screenUrl(screen, o.image)} alt=""
             className={`absolute inset-0 h-full w-full object-cover object-center ${k === i && o.effect === 'breathe' ? 'mm-breathe' : ''}`}   // animation only on its frame (it would override opacity 0)
             style={{ opacity: k === i ? undefined : 0, transition: `opacity ${swapMs}ms`,   // hidden on other frames
                      ['--mm-min' as string]: o.min, ['--mm-max' as string]: o.max,          // breathe range
                      animationDuration: `${o.period_ms / 2}ms` }} />                         // half cycle each way
      )))}
      {fog && fog.files.map((x, n) => (                              // the three fog layers (back, mid, front)
        <img key={x} src={screenUrl(screen, x)} alt=""
             className="absolute top-0 h-full max-w-none"            // 2x wide: may slide sideways
             style={{ width: '200%', left: '-50%',                   // centered, overhangs both sides
                      opacity: fog.on ? 1 : 0,                       // in: cover; out: clear
                      transform: `translateX(${fog.on ? 0 : (n % 2 ? 12 : -12)}%)`,   // drift in from alternating sides
                      transition: `opacity ${fog.half}ms ease-in-out, transform ${fog.half}ms ease-in-out` }} />
      ))}
      {sb.skip && (                                                  // top-right skip; (c): no action yet
        <button type="button" className="absolute right-2 top-2 h-11 w-16 text-[14px] text-[#E7B8C6]">
          {sb.skip.label}
        </button>
      )}
      {cap && (                                                      // the shared narration box
        <div className="absolute left-4 right-4 rounded-2xl border px-4 pb-3 pt-3"
             style={{ bottom: ended && f.end ? 34 + 52 + 12 : 24,   // above the main button once it shows
                      background: 'rgba(24,19,30,0.92)', borderColor: 'rgba(231,184,198,0.4)',   // #18131E 92%, pink 40%
                      opacity: captionOn ? 1 : 0,                    // fade in / out
                      transition: `opacity ${(captionOn ? cap.fade_in_ms : cap.fade_out_ms)}ms, bottom 300ms` }}>
          <div className="text-right text-[11px] text-[#B9A9C2]">{cap.page}</div>   {/* '1 / 3' top-right */}
          <p className="text-[16px] leading-[1.8] text-[#F3EEF5]" style={{ fontFamily: "'Noto Serif TC', serif" }}>
            {cap.text}
          </p>
        </div>
      )}
      {ended && f.end && (                                           // main button after the last frame; (c): no action
        <button type="button"
                className="absolute bottom-[34px] left-6 right-6 h-[52px] rounded-[26px] bg-[#E7B8C6] text-[16px] font-bold text-[#2A1F2E]"
                style={{ animation: 'mm-fade-in 400ms ease-out both' }}>   {/* fades in */}
          {f.end.button}
        </button>
      )}
    </main>
  );
}

/** While frame i has no caption, the previous caption text stays mounted so its fade-out can finish. */
function lastCaption(sb: Storyboard, i: number) {
  for (let k = i - 1; k >= 0; k--) if (sb.frames[k].caption) return sb.frames[k].caption;   // nearest earlier one
  return null;                                                       // none before: no box
}
```

### `src/app/[locale]/page.tsx`（修改，整檔取代）
```tsx
'use client';                                                        // LIFF sign-in runs in the browser
import { useEffect } from 'react';
import Opening from '@/components/Opening';                          // the storyboard player
import { api } from '@/lib/api';                                     // fetch + LINE ID token

export default function Home() {
  useEffect(() => {                                                  // sign in silently: creates the player on first open
    api('/api/v1/me').catch((e) => console.warn('sign-in failed', e));   // not shown over the opening
  }, []);
  return <Opening screen="scr01" file="s01_storyboard.json" />;      // opening screen 1 (序章)
}
```

### `src/app/globals.css`（修改：檔尾加上）
```css
/* Opening: lamp "breathe" between --mm-min and --mm-max (duration set per overlay) */
.mm-breathe { animation-name: mm-breathe; animation-timing-function: ease-in-out;
              animation-iteration-count: infinite; animation-direction: alternate; }
@keyframes mm-breathe { from { opacity: var(--mm-min); } to { opacity: var(--mm-max); } }
/* Opening: main button fade in */
@keyframes mm-fade-in { from { opacity: 0; } to { opacity: 1; } }
```

### `src/i18n/locales/zh-TW.json`、`en.json`（修改）
拿掉 `"home": {...}` 整段，只留 `meta`。

### 捷徑
```bash
mkdir -p web/apps/maid/public/media/opening                          # Next serves public/ at /
ln -s ../../../../../../screens/opening/scr01/final web/apps/maid/public/media/opening/scr01   # final/ only
```

## 4. 測試（寫入後，全部走 https://mymaid-dev1.yoii.ai）

1. `curl` 抓 JSON、5 張 webp、3 層霧、燈圖，每個都要回 200，大小和本機檔案一致。
2. 用瀏覽器錄一次播放，逐格核對：
   - 每張停 3.0 秒；
   - 霧 0.8 秒；
   - 三句旁白的文字和頁碼（1/3、2/3、3/3）；
   - kf2、kf4 沒有旁白框；
   - 燈的呼吸是 2.5 秒一個循環；
   - 18.2 秒後出現「繼續」；
   - 「略過序章」一開始就在；
   - 兩個按鈕按了都沒有反應。
3. 在 LINE 真機打開 `https://liff.line.me/2012752462-cUu1h15M`，由老闆看。
4. 不需要重啟服務，next dev 會自動重新載入。不會碰 envs。

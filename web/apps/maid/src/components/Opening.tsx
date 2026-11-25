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

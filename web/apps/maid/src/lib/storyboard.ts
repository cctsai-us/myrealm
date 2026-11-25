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

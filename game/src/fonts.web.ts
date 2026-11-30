// Web: a screen's font stylesheet (Google Fonts slices only the letters on screen are downloaded). Native: fonts.ts.
const done = new Set<string>();
export function loadFontCss(url?: string) {
  if (!url || done.has(url) || typeof document === 'undefined') return;
  done.add(url);
  const l = Object.assign(document.createElement('link'), { rel: 'stylesheet', href: url });
  document.head.appendChild(l);
}

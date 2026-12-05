// Owner 12-05: every pop-up over the slot (inbox, letter, 出擊準備, 搜寶, ☰ menu) darkens and blurs the screen behind it
// the same: setting overlay_rules {dim (0 = none, 1 = black), blur_px} (系統 settings), sent with every screen. Read once.
import { useEffect, useState } from 'react';
import { publicApi } from './api';
import { lang } from './i18n';

type Ov = { dim: number; blur: number };
let cached: Promise<Ov> | null = null;                                // one read for the whole app
export function useDim(): Ov {
  const [dim, setDim] = useState<Ov>({ dim: 0, blur: 0 });
  useEffect(() => {
    cached ??= publicApi<{ overlay?: { dim?: number; blur_px?: number } }>(`/api/v1/screens/home?lang=${lang()}`)
      .then((x) => ({ dim: x.overlay?.dim ?? 0, blur: x.overlay?.blur_px ?? 0 })).catch(() => { cached = null; return { dim: 0, blur: 0 }; });
    cached.then(setDim);
  }, []);
  return dim;
}

export const dimStyle = (o: Ov) => ({ position: 'absolute' as const, top: 0, left: 0, right: 0, bottom: 0, backgroundColor: `rgba(0,0,0,${o.dim})`,
  ...(o.blur ? ({ backdropFilter: `blur(${o.blur}px)`, WebkitBackdropFilter: `blur(${o.blur}px)` } as object) : {}) });   // the dark layer; blurs what is behind it (web)

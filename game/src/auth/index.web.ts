// Sign-in on the web (LINE MINI App): LIFF from LINE's CDN, LIFF ID from our API. Native uses index.native.ts.
import { API } from '../config';
const SDK = 'https://static.line-scdn.net/liff/edge/2/sdk.js';       // official LIFF SDK v2
const HOME = '/zh-TW/app/index.html';                               // the web build's entry file (app.json baseUrl)
let ready: Promise<any> | null = null;                               // init once

export async function token(): Promise<string> {
  const w = window as any;
  ready ??= (async () => {
    if (!w.liff) await new Promise<void>((ok, fail) => {             // inject the SDK
      const s = Object.assign(document.createElement('script'), { src: SDK, async: true });
      s.onload = () => ok(); s.onerror = () => fail(new Error('LIFF SDK')); document.head.appendChild(s);
    });
    const cfg = await fetch(`${API}/api/v1/liff/config`).then((r) => r.json());
    await w.liff.init({ liffId: cfg.liff_id });
    return w.liff;
  })();
  const liff = await ready;
  if (!liff.isLoggedIn()) {                                          // outside LINE: sign in with LINE, come back here
    const tries = Number(sessionStorage.getItem('liff_login') || '0');
    if (tries >= 2) { sessionStorage.removeItem('liff_login'); throw new Error('LINE 登入沒有完成，請重新整理'); }   // never loop
    sessionStorage.setItem('liff_login', String(tries + 1));
    liff.login({ redirectUri: `${location.origin}${HOME}` });       // the real file: /zh-TW/app/ alone is a 404 on static hosting
    return new Promise<string>(() => {});
  }
  sessionStorage.removeItem('liff_login');
  return liff.getIDToken() as string;
}

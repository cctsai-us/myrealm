// LINE sign-in inside the page (0050tech web/apps/site/src/lib/liff.ts): the LIFF SDK comes from LINE's CDN, no npm package.
export const API = process.env.NEXT_PUBLIC_API_BASE || '';           // '' = same origin (Caddy sends /api/* to :4800)
const SDK = 'https://static.line-scdn.net/liff/edge/2/sdk.js';       // official LIFF SDK v2

declare global { interface Window { liff?: any } }

let ready: Promise<any> | null = null;                               // init once per page load

function loadSdk(): Promise<any> {                                   // inject <script>, resolve window.liff
  if (window.liff) return Promise.resolve(window.liff);
  return new Promise((ok, fail) => {
    const s = Object.assign(document.createElement('script'), { src: SDK, async: true });
    s.onload = () => ok(window.liff);
    s.onerror = () => fail(new Error('LIFF SDK'));
    document.head.appendChild(s);
  });
}

/** A valid LINE ID token, or throws. Signs in with LINE once when the page is opened outside LINE. */
export async function idToken(): Promise<string> {
  ready ??= (async () => {
    const cfg = await fetch(`${API}/api/v1/liff/config`).then((r) => r.json());   // LIFF ID from the API (per env)
    const liff = await loadSdk();
    await liff.init({ liffId: cfg.liff_id });
    return liff;
  })();
  const liff = await ready;
  if (!liff.isLoggedIn()) {                                          // outside LINE or not signed in yet
    if (sessionStorage.getItem('liff_login')) throw new Error('login');   // guard: never loop
    sessionStorage.setItem('liff_login', '1');
    liff.login({ redirectUri: location.href });                      // comes back to this page
    return new Promise<string>(() => {});                            // page is leaving
  }
  sessionStorage.removeItem('liff_login');
  const token = liff.getIDToken() as string | null;                  // needs LIFF scope "openid"
  if (!token) throw new Error('no ID token (LIFF scope openid?)');
  return token;
}

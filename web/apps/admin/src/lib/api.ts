// Same-origin admin API: Caddy sends /api/* on the admin host to myrealm-api; Cloudflare Access adds its signed
// header, so the browser never holds a key.
export async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const r = await fetch(`/api/v1/admin${path}`, {
    ...init,
    headers: { 'Content-Type': 'application/json', ...(init?.headers ?? {}) },
    cache: 'no-store',                                               // always the current state
  });
  if (!r.ok) {
    const body = await r.json().catch(() => ({}));                   // the API's own error, if any
    throw new Error(body?.detail?.message ?? r.statusText);
  }
  return r.json() as Promise<T>;
}

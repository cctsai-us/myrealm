// Calls to the myrealm API. Public calls (screens) need no token; player calls send the LINE ID token.
import { API } from './config';
import { Platform } from 'react-native';
import { token } from './auth';
import { lang } from './i18n';

export class ApiError extends Error { constructor(public code: string, message: string, public status: number) { super(message); } }

async function call<T>(path: string, init: RequestInit = {}, auth = true): Promise<T> {
  const headers: Record<string, string> = { ...(init.headers as Record<string, string> | undefined) };
  if (auth) headers.Authorization = `Bearer ${await token()}`;
  headers['X-Client'] = JSON.stringify({ os: Platform.OS, lang: lang() });   // logged with every player action
  const r = await fetch(`${API}${path}`, { ...init, headers });
  const d = await r.json().catch(() => ({}));
  if (!r.ok) { const e = d?.detail ?? {}; throw new ApiError(e.code ?? `http.${r.status}`, e.message ?? String(r.status), r.status); }
  return d as T;
}
export const publicApi = <T,>(path: string) => call<T>(path, {}, false);
export const playerApi = <T,>(path: string, init?: RequestInit) => call<T>(path, init, true);
export const assetUrl = (u: string | null) => (u ? `${API}${u}` : null);   // /api/v1/assets/{id} -> full URL

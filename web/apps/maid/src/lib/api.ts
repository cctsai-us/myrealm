// Calls to the myrealm API as the signed-in LINE user (yoii style: errors come as {detail: {code, message}}).
import { API, idToken } from './liff';

/** An API error: `code` for the page to branch on, `message` to show. */
export class ApiError extends Error {
  constructor(public code: string, message: string, public status: number) {
    super(message);
  }
}

/** fetch + `Authorization: Bearer <LINE ID token>`; throws ApiError on any non-2xx answer. */
export async function api<T = unknown>(path: string, init: RequestInit & { json?: unknown } = {}): Promise<T> {
  const { json, headers, ...rest } = init;
  const token = await idToken();
  const r = await fetch(`${API}${path}`, {
    ...rest,
    body: json !== undefined ? JSON.stringify(json) : rest.body,
    headers: {
      ...(headers as Record<string, string> | undefined),
      Authorization: `Bearer ${token}`,
      ...(json !== undefined ? { 'Content-Type': 'application/json' } : {}),
    },
  });
  const d = await r.json().catch(() => ({}));                        // empty or non-JSON body
  if (!r.ok) {
    const detail = d && typeof d.detail === 'object' ? d.detail : {};   // {code, message} from the API
    throw new ApiError(detail.code || `http.${r.status}`, detail.message || String(r.status), r.status);
  }
  return d as T;
}

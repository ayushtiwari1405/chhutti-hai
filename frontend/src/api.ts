export const API = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");

export class ApiError extends Error {
  constructor(public status: number, message: string) {
    super(message);
  }
}

export async function api<T>(path: string, options: { token?: string; body?: unknown } = {}): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.token) headers["x-admin-token"] = options.token;
  if (options.body !== undefined) headers["content-type"] = "application/json";
  if (!API) throw new ApiError(0, "VITE_API_URL is not set.");
  let response: Response;
  try {
    response = await fetch(API + path, {
      method: options.body === undefined ? "GET" : "POST",
      headers,
      body: options.body === undefined ? undefined : JSON.stringify(options.body),
    });
  } catch {
    throw new ApiError(0, "Could not reach the server.");
  }
  const data = await response.json().catch(() => ({}));
  if (!response.ok) throw new ApiError(response.status, data.error ?? data.message ?? `HTTP ${response.status}`);
  return data as T;
}

/** Only https links are ever rendered. */
export const safeLink = (url: string | null | undefined) => (url?.startsWith("https://") ? url : undefined);

export type Lang = "hi" | "en";
export type District = { key: string; hi: string; en: string };

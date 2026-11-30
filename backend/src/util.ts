export interface Env {
  DB: D1Database;
  KV: KVNamespace;
  DEFAULT_MODEL: string;
  SITE_URL: string;
  CLI_VERSION: string;
  APK_VERSION: string;
  APK_VERSION_CODE?: string;
  GITHUB_URL: string;
  PYPI_URL: string;
  APK_URL: string;
  BRAIN_TAG: string;
  [key: string]: unknown; // GEMINI_KEY_1..15 secrets
}

export class HttpError extends Error {
  constructor(public status: number, public code: string, message?: string, public extra?: Record<string, unknown>) {
    super(message || code);
  }
}

export const CORS_HEADERS: Record<string, string> = {
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "GET,POST,PATCH,PUT,DELETE,OPTIONS",
  "Access-Control-Allow-Headers": "Authorization,Content-Type,Accept",
  "Access-Control-Max-Age": "86400",
};

export function json(data: unknown, status = 200, headers: Record<string, string> = {}): Response {
  return new Response(JSON.stringify(data), {
    status,
    headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...CORS_HEADERS, ...headers },
  });
}

export function errorResponse(status: number, code: string, message: string, extra: Record<string, unknown> = {}, headers: Record<string, string> = {}) {
  return json({ error: { code, message, ...extra } }, status, headers);
}

export const now = () => Date.now();
export const iso = (ms: number | null | undefined) => (ms ? new Date(ms).toISOString() : null);

export function uuid(): string {
  return crypto.randomUUID();
}

export function randomBytes(n: number): Uint8Array {
  const b = new Uint8Array(n);
  crypto.getRandomValues(b);
  return b;
}

export function b64url(bytes: Uint8Array): string {
  let s = "";
  for (const x of bytes) s += String.fromCharCode(x);
  return btoa(s).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

export function hex(bytes: ArrayBuffer | Uint8Array): string {
  const u = bytes instanceof Uint8Array ? bytes : new Uint8Array(bytes);
  return [...u].map((x) => x.toString(16).padStart(2, "0")).join("");
}

export function fromHex(h: string): Uint8Array {
  const out = new Uint8Array(h.length / 2);
  for (let i = 0; i < out.length; i++) out[i] = parseInt(h.substr(i * 2, 2), 16);
  return out;
}

export async function sha256Hex(s: string): Promise<string> {
  return hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
}

const CROCKFORD = "0123456789ABCDEFGHJKMNPQRSTVWXYZ";
export function crockford(n: number): string {
  const b = randomBytes(n);
  let s = "";
  for (const x of b) s += CROCKFORD[x & 31];
  return s;
}

export function randomDigits(n: number): string {
  const b = randomBytes(n);
  let s = "";
  for (const x of b) s += String(x % 10);
  return s;
}

export function timingSafeEqual(a: string, b: string): boolean {
  if (a.length !== b.length) return false;
  let r = 0;
  for (let i = 0; i < a.length; i++) r |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return r === 0;
}

export async function readJson(req: Request): Promise<Record<string, any>> {
  const len = Number(req.headers.get("content-length") || "0");
  if (len > 2_000_000) throw new HttpError(413, "payload_too_large", "Request body too large (max 2 MB)");
  const text = await req.text();
  if (!text.trim()) return {};
  if (text.length > 2_000_000) throw new HttpError(413, "payload_too_large", "Request body too large (max 2 MB)");
  try {
    const v = JSON.parse(text);
    if (v && typeof v === "object" && !Array.isArray(v)) return v;
  } catch {}
  throw new HttpError(400, "invalid_json", "Body must be a JSON object");
}

export function str(v: unknown, field: string, opts: { min?: number; max?: number; optional?: boolean } = {}): string {
  if (v === undefined || v === null || v === "") {
    if (opts.optional) return "";
    throw new HttpError(400, "invalid_input", `${field} is required`);
  }
  if (typeof v !== "string") throw new HttpError(400, "invalid_input", `${field} must be a string`);
  const s = v.trim();
  if (opts.min && s.length < opts.min) throw new HttpError(400, "invalid_input", `${field} must be at least ${opts.min} characters`);
  if (opts.max && s.length > opts.max) throw new HttpError(400, "invalid_input", `${field} must be at most ${opts.max} characters`);
  return s;
}

export function oneOf<T extends string>(v: unknown, field: string, allowed: readonly T[], def?: T): T {
  if ((v === undefined || v === null || v === "") && def !== undefined) return def;
  if (typeof v === "string" && (allowed as readonly string[]).includes(v)) return v as T;
  throw new HttpError(400, "invalid_input", `${field} must be one of: ${allowed.join(", ")}`);
}

export function parseJsonField(s: string | null | undefined, def: any = {}): any {
  if (!s) return def;
  try {
    return JSON.parse(s);
  } catch {
    return def;
  }
}

export function clientIp(req: Request): string {
  return req.headers.get("cf-connecting-ip") || req.headers.get("x-forwarded-for") || "0.0.0.0";
}

/** Fixed-window rate limit backed by D1 (KV's free tier only allows 1k writes/day). */
export async function rateLimit(env: Env, key: string, limit: number, windowSec: number): Promise<void> {
  const t = now();
  const reset = t + windowSec * 1000;
  const row = await env.DB.prepare(
    `INSERT INTO rate_limits(key,count,reset_at) VALUES(?1,1,?2)
     ON CONFLICT(key) DO UPDATE SET
       count = CASE WHEN rate_limits.reset_at < ?3 THEN 1 ELSE rate_limits.count + 1 END,
       reset_at = CASE WHEN rate_limits.reset_at < ?3 THEN ?2 ELSE rate_limits.reset_at END
     RETURNING count, reset_at`
  )
    .bind(key, reset, t)
    .first<{ count: number; reset_at: number }>();
  if (row && row.count > limit) {
    const retry = Math.max(1, Math.ceil((row.reset_at - t) / 1000));
    throw new HttpError(429, "rate_limited", `Too many requests. Try again in ${retry}s.`, { retry_after: retry });
  }
}

export function escapeHtml(s: string): string {
  return String(s ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#39;");
}

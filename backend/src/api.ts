import qrcode from "qrcode-generator";
import { activeModel, chatOnce, chatStream } from "./ai";
import { hashPassword, newToken, newTotpSecret, verifyPassword, verifyTotp } from "./crypto";
import { releaseCheck, releaseInfo } from "./release";
import { findSkill, listSkills, searchSkills } from "./skills";
import {
  Env, HttpError, b64url, clientIp, crockford, errorResponse, iso, json, now, oneOf, parseJsonField,
  randomBytes, randomDigits, rateLimit, readJson, sha256Hex, str, uuid,
} from "./util";

// ------------------------------------------------------------------ types
interface UserRow {
  id: string; email: string; name: string; pass_hash: string; pass_salt: string; terminal_id: string;
  totp_secret: string | null; totp_pending: string | null; totp_enabled: number; prefs: string; created_at: number;
}
interface Ctx { user: UserRow; sessionId: string; deviceId: string; client: string; }
type Handler = (req: Request, env: Env, p: Record<string, string>, url: URL, ctx: ExecutionContext) => Promise<Response>;

const SESSION_TTL = 180 * 24 * 3600 * 1000;
const ONLINE_MS = 60_000;
const CLIENTS = ["cli", "mobile", "web"] as const;
const ROLES = ["user", "assistant", "system", "tool", "event"] as const;
const KINDS = ["text", "file", "task", "permission", "preview", "status"] as const;
const SOURCES = ["terminal", "mobile"] as const;
const REPEATS = ["none", "daily", "weekly"] as const;

// ------------------------------------------------------------------ serializers
export function userJson(u: UserRow) {
  return { id: u.id, email: u.email, name: u.name, terminal_id: u.terminal_id, totp_enabled: !!u.totp_enabled, created_at: iso(u.created_at), prefs: parseJsonField(u.prefs, {}) };
}
function chatJson(c: any, me?: string) {
  return { id: c.id, title: c.title, origin: c.origin, device_id: c.device_id || null, updated_at: iso(c.updated_at), created_at: iso(c.created_at), last_message: c.last_message || null, owner: me && c.user_id !== me ? "paired" : "self" };
}
function msgJson(m: any) {
  return { seq: m.seq, id: m.id, chat_id: m.chat_id, role: m.role, content: m.content, kind: m.kind, meta: parseJsonField(m.meta, {}), created_at: iso(m.created_at), source: m.source };
}
function taskJson(t: any) {
  return { id: t.id, chat_id: t.chat_id || null, device_id: t.device_id || null, prompt: t.prompt, run_at: iso(t.run_at), repeat: t.repeat, timezone: t.timezone, status: t.status, last_status: t.last_status || null, last_result: t.last_result || null, run_count: t.run_count, created_at: iso(t.created_at), updated_at: iso(t.updated_at) };
}
function deviceJson(d: any, ctx: Ctx, terminalIds: Record<string, string>) {
  return { id: d.id, client: d.client, device_name: d.device_name, online: now() - (d.last_seen || 0) < ONLINE_MS, last_seen: iso(d.last_seen), cwd: d.cwd || null, status: d.status || null, current: d.id === ctx.deviceId, owner: d.user_id === ctx.user.id ? "self" : "paired", terminal_id: terminalIds[d.user_id] || null, created_at: iso(d.created_at) };
}
function notifJson(n: any) {
  return { id: n.id, seq: n.seq, title: n.title, body: n.body, kind: n.kind, read: !!n.read, created_at: iso(n.created_at) };
}

// ------------------------------------------------------------------ helpers
async function emit(env: Env, userId: string, type: string, data: unknown) {
  await env.DB.prepare("INSERT INTO events(user_id,type,data,created_at) VALUES(?,?,?,?)").bind(userId, type, JSON.stringify(data), now()).run();
}

async function accessibleIds(env: Env, me: string): Promise<string[]> {
  const r = await env.DB.prepare("SELECT owner_id FROM links WHERE viewer_id=?").bind(me).all<{ owner_id: string }>();
  return [me, ...r.results.map((x) => x.owner_id)];
}
const ph = (n: number) => Array(n).fill("?").join(",");

async function getChat(env: Env, ctx: Ctx, id: string, ownerOnly = false) {
  const c: any = await env.DB.prepare("SELECT * FROM chats WHERE id=?").bind(id).first();
  if (!c) throw new HttpError(404, "not_found", "Chat not found");
  if (c.user_id !== ctx.user.id) {
    const ids = await accessibleIds(env, ctx.user.id);
    if (!ids.includes(c.user_id) || ownerOnly) throw new HttpError(404, "not_found", "Chat not found");
  }
  return c;
}

async function getDeviceAccessible(env: Env, ctx: Ctx, id: string) {
  const d: any = await env.DB.prepare("SELECT * FROM devices WHERE id=?").bind(id).first();
  if (!d) throw new HttpError(404, "not_found", "Device not found");
  const ids = await accessibleIds(env, ctx.user.id);
  if (!ids.includes(d.user_id)) throw new HttpError(404, "not_found", "Device not found");
  return d;
}

async function createSession(env: Env, userId: string, client: string, deviceName: string) {
  const token = newToken();
  const t = now();
  const deviceId = uuid();
  await env.DB.batch([
    env.DB.prepare("INSERT INTO devices(id,user_id,client,device_name,last_seen,created_at) VALUES(?,?,?,?,?,?)").bind(deviceId, userId, client, deviceName.slice(0, 80), t, t),
    env.DB.prepare("INSERT INTO sessions(id,user_id,device_id,token_hash,client,created_at,last_seen,expires_at) VALUES(?,?,?,?,?,?,?,?)").bind(uuid(), userId, deviceId, await sha256Hex(token), client, t, t, t + SESSION_TTL),
  ]);
  return { token, deviceId };
}

function clientOf(v: unknown): string {
  return typeof v === "string" && (CLIENTS as readonly string[]).includes(v) ? v : "web";
}

async function authenticate(req: Request, env: Env): Promise<Ctx> {
  const h = req.headers.get("authorization") || "";
  const m = h.match(/^Bearer\s+(\S+)$/i);
  if (!m) throw new HttpError(401, "unauthorized", "Missing Bearer token");
  const row: any = await env.DB.prepare(
    "SELECT s.id AS sid, s.device_id, s.client AS sclient, s.last_seen AS slast, s.expires_at, u.* FROM sessions s JOIN users u ON u.id=s.user_id WHERE s.token_hash=?"
  ).bind(await sha256Hex(m[1])).first();
  if (!row || row.expires_at < now()) throw new HttpError(401, "unauthorized", "Invalid or expired session");
  const t = now();
  if (t - row.slast > 30_000) {
    await env.DB.batch([
      env.DB.prepare("UPDATE sessions SET last_seen=? WHERE id=?").bind(t, row.sid),
      env.DB.prepare("UPDATE devices SET last_seen=? WHERE id=?").bind(t, row.device_id),
    ]);
  }
  const { sid, device_id, sclient, slast, expires_at, ...user } = row;
  return { user: user as UserRow, sessionId: sid, deviceId: device_id, client: sclient };
}

function validEmail(e: string) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/.test(e) && e.length <= 254;
}

async function newTerminalId(env: Env): Promise<string> {
  for (let i = 0; i < 8; i++) {
    const id = `QJC-${crockford(4)}-${crockford(4)}`;
    const ex = await env.DB.prepare("SELECT 1 FROM users WHERE terminal_id=?").bind(id).first();
    if (!ex) return id;
  }
  throw new HttpError(500, "internal", "Could not allocate terminal id");
}

function qrSvg(text: string): string {
  const q = qrcode(0, "M");
  q.addData(text);
  q.make();
  return q.createSvgTag({ cellSize: 6, margin: 2, scalable: true });
}

function intParam(url: URL, name: string, def: number): number {
  const v = url.searchParams.get(name);
  if (v === null || v === "") return def;
  const n = Number(v);
  if (!Number.isFinite(n)) throw new HttpError(400, "invalid_input", `${name} must be a number`);
  return Math.floor(n);
}

// ------------------------------------------------------------------ routes
const routes: [string, RegExp, Handler, boolean][] = []; // method, pattern, handler, requiresAuth
function route(method: string, path: string, handler: (req: Request, env: Env, p: Record<string, string>, url: URL, ctx: Ctx | null, ec: ExecutionContext) => Promise<Response>, auth = true) {
  const re = new RegExp("^" + path.replace(/:(\w+)/g, "(?<$1>[^/]+)") + "/?$");
  routes.push([method, re, handler as any, auth]);
}

// ---------- meta
route("GET", "/api", async (_r, env) => json({ name: "QJarCode API", version: 1, docs: env.SITE_URL + "/belgeler/api" }), false);
route("GET", "/api/health", async () => json({ ok: true, time: new Date().toISOString() }), false);

// ---------- auth
route("POST", "/api/auth/signup", async (req, env) => {
  await rateLimit(env, "signup:" + clientIp(req), 30, 3600);
  const b = await readJson(req);
  const email = str(b.email, "email", { max: 254 }).toLowerCase();
  if (!validEmail(email)) throw new HttpError(400, "invalid_email", "Invalid email address");
  const password = typeof b.password === "string" ? b.password : "";
  if (password.length < 8 || password.length > 200) throw new HttpError(400, "weak_password", "Password must be 8-200 characters");
  const name = str(b.name, "name", { min: 1, max: 60 });
  const exists = await env.DB.prepare("SELECT 1 FROM users WHERE email=?").bind(email).first();
  if (exists) throw new HttpError(409, "email_taken", "An account with this email already exists");
  const { hash, salt } = await hashPassword(password);
  const id = uuid();
  const t = now();
  const lang = b.lang === "en" ? "en" : "tr";
  await env.DB.prepare("INSERT INTO users(id,email,name,pass_hash,pass_salt,terminal_id,prefs,created_at) VALUES(?,?,?,?,?,?,?,?)")
    .bind(id, email, name, hash, salt, await newTerminalId(env), JSON.stringify({ lang }), t).run();
  const client = clientOf(b.client);
  const { token, deviceId } = await createSession(env, id, client, str(b.device_name, "device_name", { optional: true, max: 80 }) || defaultDeviceName(client, req));
  const user = (await env.DB.prepare("SELECT * FROM users WHERE id=?").bind(id).first()) as UserRow;
  return json({ token, user: userJson(user), device_id: deviceId }, 201);
}, false);

function defaultDeviceName(client: string, req: Request) {
  const ua = req.headers.get("user-agent") || "";
  if (client === "web") return /Android/i.test(ua) ? "Web (Android)" : /iPhone|iPad/i.test(ua) ? "Web (iOS)" : /Windows/i.test(ua) ? "Web (Windows)" : /Mac OS/i.test(ua) ? "Web (macOS)" : "Web";
  return client === "cli" ? "Terminal" : "Mobile";
}

route("POST", "/api/auth/login", async (req, env) => {
  const b = await readJson(req);
  const email = str(b.email, "email", { max: 254 }).toLowerCase();
  await rateLimit(env, "login-ip:" + clientIp(req), 60, 300);
  await rateLimit(env, "login:" + email, 10, 300);
  const password = typeof b.password === "string" ? b.password : "";
  const u = (await env.DB.prepare("SELECT * FROM users WHERE email=?").bind(email).first()) as UserRow | null;
  if (!u || !(await verifyPassword(password, u.pass_hash, u.pass_salt))) throw new HttpError(401, "invalid_credentials", "Email or password is incorrect");
  if (u.totp_enabled) {
    const code = b.totp ?? b.code;
    if (!code) throw new HttpError(401, "totp_required", "Two-factor code required");
    if (!(await verifyTotp(u.totp_secret!, String(code)))) throw new HttpError(401, "invalid_totp", "Two-factor code is incorrect");
  }
  const client = clientOf(b.client);
  const { token, deviceId } = await createSession(env, u.id, client, str(b.device_name, "device_name", { optional: true, max: 80 }) || defaultDeviceName(client, req));
  return json({ token, user: userJson(u), device_id: deviceId });
}, false);

route("POST", "/api/auth/logout", async (_req, env, _p, _u, ctx) => {
  await env.DB.batch([
    env.DB.prepare("DELETE FROM sessions WHERE id=?").bind(ctx!.sessionId),
    env.DB.prepare("DELETE FROM devices WHERE id=? AND NOT EXISTS (SELECT 1 FROM sessions WHERE device_id=?)").bind(ctx!.deviceId, ctx!.deviceId),
  ]);
  return json({ ok: true });
});

route("GET", "/api/me", async (_r, _e, _p, _u, ctx) => json({ user: userJson(ctx!.user) }));
route("PATCH", "/api/me", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const u = ctx!.user;
  let name = u.name;
  let prefs = parseJsonField(u.prefs, {});
  if (b.name !== undefined) name = str(b.name, "name", { min: 1, max: 60 });
  if (b.prefs !== undefined) {
    if (!b.prefs || typeof b.prefs !== "object" || Array.isArray(b.prefs)) throw new HttpError(400, "invalid_input", "prefs must be an object");
    prefs = { ...prefs, ...b.prefs };
    for (const k of Object.keys(prefs)) if (prefs[k] === null) delete prefs[k];
    if (JSON.stringify(prefs).length > 8000) throw new HttpError(400, "invalid_input", "prefs too large");
  }
  await env.DB.prepare("UPDATE users SET name=?, prefs=? WHERE id=?").bind(name, JSON.stringify(prefs), u.id).run();
  return json({ user: userJson({ ...u, name, prefs: JSON.stringify(prefs) }) });
});

route("POST", "/api/auth/totp/setup", async (_req, env, _p, _u, ctx) => {
  const u = ctx!.user;
  if (u.totp_enabled) throw new HttpError(409, "totp_already_enabled", "2FA is already enabled");
  const secret = newTotpSecret();
  await env.DB.prepare("UPDATE users SET totp_pending=? WHERE id=?").bind(secret, u.id).run();
  const uri = `otpauth://totp/${encodeURIComponent("QJarCode:" + u.email)}?secret=${secret}&issuer=QJarCode&algorithm=SHA1&digits=6&period=30`;
  return json({ secret, otpauth_uri: uri, qr_svg: qrSvg(uri) });
});
route("POST", "/api/auth/totp/enable", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const u = ctx!.user;
  await rateLimit(env, "totp:" + u.id, 10, 300);
  if (u.totp_enabled) throw new HttpError(409, "totp_already_enabled", "2FA is already enabled");
  if (!u.totp_pending) throw new HttpError(400, "totp_not_setup", "Call /auth/totp/setup first");
  if (!(await verifyTotp(u.totp_pending, String(b.code ?? "")))) throw new HttpError(400, "invalid_totp", "Code is incorrect");
  await env.DB.prepare("UPDATE users SET totp_secret=totp_pending, totp_pending=NULL, totp_enabled=1 WHERE id=?").bind(u.id).run();
  return json({ ok: true, totp_enabled: true });
});
route("POST", "/api/auth/totp/disable", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const u = ctx!.user;
  await rateLimit(env, "totp:" + u.id, 10, 300);
  if (!u.totp_enabled) throw new HttpError(400, "totp_not_enabled", "2FA is not enabled");
  if (!(await verifyTotp(u.totp_secret!, String(b.code ?? "")))) throw new HttpError(400, "invalid_totp", "Code is incorrect");
  await env.DB.prepare("UPDATE users SET totp_secret=NULL, totp_pending=NULL, totp_enabled=0 WHERE id=?").bind(u.id).run();
  return json({ ok: true, totp_enabled: false });
});

route("POST", "/api/auth/password/change", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const u = ctx!.user;
  await rateLimit(env, "pwchange:" + u.id, 10, 600);
  const cur = String(b.current_password ?? b.old_password ?? "");
  const nw = typeof b.new_password === "string" ? b.new_password : "";
  if (nw.length < 8 || nw.length > 200) throw new HttpError(400, "weak_password", "Password must be 8-200 characters");
  if (!(await verifyPassword(cur, u.pass_hash, u.pass_salt))) throw new HttpError(401, "invalid_credentials", "Current password is incorrect");
  const { hash, salt } = await hashPassword(nw);
  await env.DB.batch([
    env.DB.prepare("UPDATE users SET pass_hash=?, pass_salt=? WHERE id=?").bind(hash, salt, u.id),
    env.DB.prepare("DELETE FROM sessions WHERE user_id=? AND id<>?").bind(u.id, ctx!.sessionId),
  ]);
  return json({ ok: true });
});

route("POST", "/api/auth/reset/request", async (req, env) => {
  const b = await readJson(req);
  const email = str(b.email, "email", { max: 254 }).toLowerCase();
  await rateLimit(env, "reset-ip:" + clientIp(req), 20, 3600);
  await rateLimit(env, "reset:" + email, 5, 3600);
  const u = (await env.DB.prepare("SELECT * FROM users WHERE email=?").bind(email).first()) as UserRow | null;
  if (u) {
    const code = randomDigits(6);
    const t = now();
    await env.DB.prepare("INSERT INTO password_resets(id,user_id,code_hash,created_at,expires_at) VALUES(?,?,?,?,?)").bind(uuid(), u.id, await sha256Hex(u.id + ":" + code), t, t + 30 * 60_000).run();
    const en = parseJsonField(u.prefs, {}).lang === "en";
    const n = { id: uuid(), title: en ? "Password reset code" : "Şifre sıfırlama kodu", body: en ? `${u.name}, your QJarCode password reset code is ${code}. It is valid for 30 minutes. If you did not request this, ignore it.` : `${u.name}, QJarCode şifre sıfırlama kodun: ${code}. 30 dakika geçerli. Sen istemediysen bu mesajı yok say.` };
    const r = await env.DB.prepare("INSERT INTO notifications(id,user_id,title,body,kind,created_at) VALUES(?,?,?,?,?,?) RETURNING seq").bind(n.id, u.id, n.title, n.body, "security", t).first<{ seq: number }>();
    await emit(env, u.id, "notification", notifJson({ ...n, seq: r!.seq, kind: "security", read: 0, created_at: t }));
  }
  return json({ ok: true, delivery: "signed_in_devices", message: "If the account exists, a 6-digit code was sent to its signed-in devices (notifications)." });
}, false);

route("POST", "/api/auth/reset/confirm", async (req, env) => {
  const b = await readJson(req);
  const email = str(b.email, "email", { max: 254 }).toLowerCase();
  await rateLimit(env, "resetc:" + email, 8, 900);
  const code = String(b.code ?? "").trim();
  const nw = typeof b.new_password === "string" ? b.new_password : "";
  if (nw.length < 8 || nw.length > 200) throw new HttpError(400, "weak_password", "Password must be 8-200 characters");
  const u = (await env.DB.prepare("SELECT * FROM users WHERE email=?").bind(email).first()) as UserRow | null;
  const bad = new HttpError(400, "invalid_code", "Reset code is invalid or expired");
  if (!u) throw bad;
  const r: any = await env.DB.prepare("SELECT * FROM password_resets WHERE user_id=? AND code_hash=? AND used=0 AND expires_at>?").bind(u.id, await sha256Hex(u.id + ":" + code), now()).first();
  if (!r) throw bad;
  const { hash, salt } = await hashPassword(nw);
  await env.DB.batch([
    env.DB.prepare("UPDATE users SET pass_hash=?, pass_salt=? WHERE id=?").bind(hash, salt, u.id),
    env.DB.prepare("UPDATE password_resets SET used=1 WHERE user_id=?").bind(u.id),
    env.DB.prepare("DELETE FROM sessions WHERE user_id=?").bind(u.id),
  ]);
  return json({ ok: true });
}, false);

// ---------- QR login
route("POST", "/api/auth/qr/start", async (req, env) => {
  await rateLimit(env, "qr:" + clientIp(req), 30, 60);
  const b = await readJson(req);
  const code = b64url(randomBytes(18));
  const t = now();
  const client = b.client === "mobile" || b.client === "web" ? b.client : "cli";
  await env.DB.prepare("INSERT INTO qr_logins(code,client,device_name,created_at,expires_at) VALUES(?,?,?,?,?)")
    .bind(code, client, (str(b.device_name, "device_name", { optional: true, max: 80 }) || "Terminal"), t, t + 300_000).run();
  const payload = `qjarcode://login?c=${code}`;
  return json({ code, qr_payload: payload, expires_in: 300, approve_url: `${env.SITE_URL}/hesap?qr=${code}`, qr_svg: qrSvg(payload) });
}, false);

route("POST", "/api/auth/qr/approve", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  let code = str(b.code, "code", { max: 200 });
  const m = code.match(/[?&]c=([A-Za-z0-9_-]+)/);
  if (m) code = m[1];
  const row: any = await env.DB.prepare("SELECT * FROM qr_logins WHERE code=?").bind(code).first();
  if (!row || row.expires_at < now() || row.status !== "pending") throw new HttpError(404, "qr_invalid", "QR code is invalid or expired");
  const { token, deviceId } = await createSession(env, ctx!.user.id, row.client, row.device_name);
  const r = await env.DB.prepare("UPDATE qr_logins SET status='approved', user_id=?, token=? WHERE code=? AND status='pending'").bind(ctx!.user.id, token, code).run();
  if (!r.meta.changes) throw new HttpError(409, "qr_invalid", "QR code already used");
  await emit(env, ctx!.user.id, "device", { action: "added", device_id: deviceId, device_name: row.device_name, client: row.client });
  return json({ ok: true, device_name: row.device_name, device_id: deviceId });
});

route("GET", "/api/auth/qr/poll", async (req, env, _p, url) => {
  const code = url.searchParams.get("c") || url.searchParams.get("code") || "";
  await rateLimit(env, "qrpoll:" + clientIp(req), 120, 60);
  const row: any = await env.DB.prepare("SELECT * FROM qr_logins WHERE code=?").bind(code).first();
  if (!row || row.status === "consumed" || (row.status === "pending" && row.expires_at < now())) return json({ status: "expired" });
  if (row.status === "pending") return json({ status: "pending", expires_in: Math.max(0, Math.round((row.expires_at - now()) / 1000)) });
  const u = (await env.DB.prepare("SELECT * FROM users WHERE id=?").bind(row.user_id).first()) as UserRow;
  await env.DB.prepare("UPDATE qr_logins SET status='consumed', token=NULL WHERE code=?").bind(code).run();
  const dev: any = await env.DB.prepare("SELECT device_id FROM sessions WHERE token_hash=?").bind(await sha256Hex(row.token)).first();
  return json({ status: "approved", token: row.token, user: userJson(u), device_id: dev?.device_id || null });
}, false);

// ---------- devices & pairing
route("GET", "/api/devices", async (_r, env, _p, _u, ctx) => {
  const ids = await accessibleIds(env, ctx!.user.id);
  const r = await env.DB.prepare(`SELECT * FROM devices WHERE user_id IN (${ph(ids.length)}) ORDER BY last_seen DESC`).bind(...ids).all();
  const tids: Record<string, string> = {};
  const us = await env.DB.prepare(`SELECT id, terminal_id FROM users WHERE id IN (${ph(ids.length)})`).bind(...ids).all<any>();
  for (const u of us.results) tids[u.id] = u.terminal_id;
  return json(r.results.map((d) => deviceJson(d, ctx!, tids)));
});
route("DELETE", "/api/devices/:id", async (_r, env, p, _u, ctx) => {
  const d: any = await env.DB.prepare("SELECT * FROM devices WHERE id=? AND user_id=?").bind(p.id, ctx!.user.id).first();
  if (!d) throw new HttpError(404, "not_found", "Device not found");
  await env.DB.batch([
    env.DB.prepare("DELETE FROM sessions WHERE device_id=? AND user_id=?").bind(p.id, ctx!.user.id),
    env.DB.prepare("DELETE FROM devices WHERE id=? AND user_id=?").bind(p.id, ctx!.user.id),
  ]);
  await emit(env, ctx!.user.id, "device", { action: "removed", device_id: p.id });
  return json({ ok: true });
});
route("POST", "/api/devices/heartbeat", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  let deviceId = ctx!.deviceId;
  if (b.device_id) {
    const d: any = await env.DB.prepare("SELECT id FROM devices WHERE id=? AND user_id=?").bind(String(b.device_id), ctx!.user.id).first();
    if (d) deviceId = d.id;
  }
  const d: any = await env.DB.prepare("SELECT * FROM devices WHERE id=?").bind(deviceId).first();
  const t = now();
  const cwd = b.cwd !== undefined ? String(b.cwd ?? "").slice(0, 500) : d?.cwd;
  const status = b.status !== undefined ? String(b.status ?? "").slice(0, 60) : d?.status;
  if (d && (t - (d.last_seen || 0) > 25_000 || cwd !== d.cwd || status !== d.status)) {
    const wasOffline = t - (d.last_seen || 0) > ONLINE_MS;
    await env.DB.prepare("UPDATE devices SET last_seen=?, cwd=?, status=? WHERE id=?").bind(t, cwd ?? null, status ?? null, deviceId).run();
    if (wasOffline || status !== d.status) await emit(env, ctx!.user.id, "device", { action: "status", device_id: deviceId, online: true, status, cwd });
  }
  return json({ device_id: deviceId, server_time: new Date(t).toISOString() });
});
route("POST", "/api/devices/pair/start", async (_req, env, _p, _u, ctx) => {
  await rateLimit(env, "pairstart:" + ctx!.user.id, 30, 600);
  const pin = randomDigits(6);
  const t = now();
  await env.DB.prepare("INSERT INTO pair_pins(id,user_id,device_id,pin,created_at,expires_at) VALUES(?,?,?,?,?,?)").bind(uuid(), ctx!.user.id, ctx!.deviceId, pin, t, t + 600_000).run();
  return json({ pin, expires_in: 600, terminal_id: ctx!.user.terminal_id, device_id: ctx!.deviceId });
});
route("POST", "/api/devices/pair/confirm", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  await rateLimit(env, "pairconfirm:" + ctx!.user.id, 10, 600);
  const tid = str(b.terminal_id, "terminal_id", { max: 20 }).toUpperCase().replace(/\s+/g, "");
  const pin = String(b.pin ?? "").replace(/\s+/g, "");
  const owner = (await env.DB.prepare("SELECT * FROM users WHERE terminal_id=?").bind(tid).first()) as UserRow | null;
  const bad = new HttpError(400, "invalid_pin", "Terminal ID or PIN is invalid or expired");
  if (!owner || !/^\d{6}$/.test(pin)) throw bad;
  const row: any = await env.DB.prepare("SELECT * FROM pair_pins WHERE user_id=? AND pin=? AND used=0 AND expires_at>?").bind(owner.id, pin, now()).first();
  if (!row) throw bad;
  const stmts = [env.DB.prepare("UPDATE pair_pins SET used=1 WHERE id=?").bind(row.id)];
  if (owner.id !== ctx!.user.id) stmts.push(env.DB.prepare("INSERT OR IGNORE INTO links(owner_id,viewer_id,created_at) VALUES(?,?,?)").bind(owner.id, ctx!.user.id, now()));
  await env.DB.batch(stmts);
  await emit(env, owner.id, "device", { action: "paired", device_id: ctx!.deviceId, by: ctx!.user.name });
  return json({ ok: true, terminal: { terminal_id: owner.terminal_id, name: owner.name, device_id: row.device_id, same_account: owner.id === ctx!.user.id } });
});
route("GET", "/api/pairs", async (_r, env, _p, _u, ctx) => {
  const r = await env.DB.prepare("SELECT u.terminal_id, u.name, l.created_at, 'terminal' AS role FROM links l JOIN users u ON u.id=l.owner_id WHERE l.viewer_id=? UNION ALL SELECT u.terminal_id, u.name, l.created_at, 'viewer' AS role FROM links l JOIN users u ON u.id=l.viewer_id WHERE l.owner_id=?").bind(ctx!.user.id, ctx!.user.id).all<any>();
  return json(r.results.map((x) => ({ terminal_id: x.role === "terminal" ? x.terminal_id : null, name: x.name, role: x.role, created_at: iso(x.created_at) })));
});
route("DELETE", "/api/pairs/:terminal_id", async (_r, env, p, _u, ctx) => {
  const o: any = await env.DB.prepare("SELECT id FROM users WHERE terminal_id=?").bind(decodeURIComponent(p.terminal_id).toUpperCase()).first();
  if (o) await env.DB.prepare("DELETE FROM links WHERE (owner_id=? AND viewer_id=?) OR (owner_id=? AND viewer_id=?)").bind(o.id, ctx!.user.id, ctx!.user.id, o.id).run();
  return json({ ok: true });
});

// ---------- chats
route("GET", "/api/chats", async (_r, env, _p, url, ctx) => {
  const ids = await accessibleIds(env, ctx!.user.id);
  const limit = Math.min(500, Math.max(1, intParam(url, "limit", 200)));
  const r = await env.DB.prepare(`SELECT * FROM chats WHERE user_id IN (${ph(ids.length)}) ORDER BY updated_at DESC LIMIT ?`).bind(...ids, limit).all();
  return json(r.results.map((c) => chatJson(c, ctx!.user.id)));
});
route("POST", "/api/chats", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const title = str(b.title, "title", { optional: true, max: 200 }) || "Yeni sohbet";
  const origin = oneOf(b.origin, "origin", ["terminal", "mobile"] as const, ctx!.client === "cli" ? "terminal" : "mobile");
  let owner = ctx!.user.id;
  let deviceId: string | null = null;
  if (b.device_id) {
    const d = await getDeviceAccessible(env, ctx!, String(b.device_id));
    deviceId = d.id;
    owner = d.user_id;
  }
  const t = now();
  const c = { id: uuid(), user_id: owner, title, origin, device_id: deviceId, last_message: null, created_at: t, updated_at: t };
  await env.DB.prepare("INSERT INTO chats(id,user_id,title,origin,device_id,created_at,updated_at) VALUES(?,?,?,?,?,?,?)").bind(c.id, owner, title, origin, deviceId, t, t).run();
  await emit(env, owner, "chat", { action: "created", chat: chatJson(c) });
  return json(chatJson(c, ctx!.user.id), 201);
});
route("GET", "/api/chats/:id", async (_r, env, p, _u, ctx) => json(chatJson(await getChat(env, ctx!, p.id), ctx!.user.id)));
route("PATCH", "/api/chats/:id", async (req, env, p, _u, ctx) => {
  const c = await getChat(env, ctx!, p.id);
  const b = await readJson(req);
  const title = str(b.title, "title", { min: 1, max: 200 });
  const t = now();
  await env.DB.prepare("UPDATE chats SET title=?, updated_at=? WHERE id=?").bind(title, t, c.id).run();
  const nc = { ...c, title, updated_at: t };
  await emit(env, c.user_id, "chat", { action: "updated", chat: chatJson(nc) });
  return json(chatJson(nc, ctx!.user.id));
});
route("DELETE", "/api/chats/:id", async (_r, env, p, _u, ctx) => {
  const c = await getChat(env, ctx!, p.id, true);
  await env.DB.batch([
    env.DB.prepare("DELETE FROM messages WHERE chat_id=?").bind(c.id),
    env.DB.prepare("DELETE FROM permissions WHERE chat_id=?").bind(c.id),
    env.DB.prepare("DELETE FROM chats WHERE id=?").bind(c.id),
  ]);
  await emit(env, c.user_id, "chat", { action: "deleted", chat_id: c.id });
  return json({ ok: true });
});

// ---------- messages
route("GET", "/api/chats/:id/messages", async (_r, env, p, url, ctx) => {
  const c = await getChat(env, ctx!, p.id);
  const after = intParam(url, "after", 0);
  const limit = Math.min(1000, Math.max(1, intParam(url, "limit", 500)));
  const r = await env.DB.prepare("SELECT * FROM messages WHERE chat_id=? AND seq>? ORDER BY seq ASC LIMIT ?").bind(c.id, after, limit).all();
  return json(r.results.map(msgJson));
});
route("POST", "/api/chats/:id/messages", async (req, env, p, _u, ctx) => {
  const c = await getChat(env, ctx!, p.id);
  const b = await readJson(req);
  await rateLimit(env, "msg:" + ctx!.user.id, 240, 60);
  const role = oneOf(b.role, "role", ROLES, "user");
  const kind = oneOf(b.kind, "kind", KINDS, "text");
  const source = oneOf(b.source, "source", SOURCES, ctx!.client === "cli" ? "terminal" : "mobile");
  const content = typeof b.content === "string" ? b.content : b.content == null ? "" : JSON.stringify(b.content);
  if (content.length > 200_000) throw new HttpError(413, "payload_too_large", "content max 200k chars");
  const meta = b.meta && typeof b.meta === "object" && !Array.isArray(b.meta) ? b.meta : {};
  const metaStr = JSON.stringify(meta);
  if (metaStr.length > 300_000) throw new HttpError(413, "payload_too_large", "meta too large");
  if (kind === "file" && meta.url && !/^https?:\/\//i.test(String(meta.url))) throw new HttpError(400, "invalid_input", "file meta.url must be http(s)");
  const t = now();
  const id = uuid();
  const preview = (kind === "text" ? content : kind === "file" ? `📎 ${meta.name || "file"}` : kind === "permission" ? `🔐 ${meta.action || "permission"}` : kind === "preview" ? `🧩 ${meta.filename || "code"}` : kind === "task" ? `⏰ ${content}` : content).slice(0, 200);
  const stmts = [
    env.DB.prepare("INSERT INTO messages(id,chat_id,user_id,role,content,kind,meta,source,author_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?) RETURNING seq").bind(id, c.id, c.user_id, role, content, kind, metaStr, source, ctx!.user.id, t),
    env.DB.prepare("UPDATE chats SET updated_at=?, last_message=? WHERE id=?").bind(t, kind === "status" ? c.last_message : preview, c.id),
  ];
  if (kind === "permission" && meta.request_id && (!meta.status || meta.status === "pending")) {
    stmts.push(env.DB.prepare("INSERT OR REPLACE INTO permissions(request_id,user_id,chat_id,message_id,action,command,path,status,created_at) VALUES(?,?,?,?,?,?,?,'pending',?)")
      .bind(String(meta.request_id).slice(0, 100), c.user_id, c.id, id, String(meta.action ?? "").slice(0, 200), meta.command ? String(meta.command).slice(0, 2000) : null, meta.path ? String(meta.path).slice(0, 1000) : null, t));
  }
  const res = await env.DB.batch(stmts);
  const seq = (res[0].results[0] as any).seq;
  const m = msgJson({ seq, id, chat_id: c.id, role, content, kind, meta: metaStr, source, created_at: t });
  await emit(env, c.user_id, "message", { chat_id: c.id, message: m });
  return json(m, 201);
});

// ---------- permissions
route("GET", "/api/permissions", async (_r, env, _p, url, ctx) => {
  const ids = await accessibleIds(env, ctx!.user.id);
  const st = url.searchParams.get("status");
  const r = await env.DB.prepare(`SELECT * FROM permissions WHERE user_id IN (${ph(ids.length)}) ${st ? "AND status=?" : ""} ORDER BY created_at DESC LIMIT 100`).bind(...ids, ...(st ? [st] : [])).all<any>();
  return json(r.results.map((x) => ({ request_id: x.request_id, chat_id: x.chat_id, message_id: x.message_id, action: x.action, command: x.command, path: x.path, status: x.status, created_at: iso(x.created_at), decided_at: iso(x.decided_at) })));
});
route("POST", "/api/permissions/:request_id", async (req, env, p, _u, ctx) => {
  const b = await readJson(req);
  const decision = oneOf(b.decision, "decision", ["approve", "deny"] as const);
  const ids = await accessibleIds(env, ctx!.user.id);
  const perm: any = await env.DB.prepare(`SELECT * FROM permissions WHERE request_id=? AND user_id IN (${ph(ids.length)})`).bind(decodeURIComponent(p.request_id), ...ids).first();
  if (!perm) throw new HttpError(404, "not_found", "Permission request not found");
  if (perm.status !== "pending") throw new HttpError(409, "already_decided", `Already ${perm.status}`);
  const status = decision === "approve" ? "approved" : "denied";
  const t = now();
  const id = uuid();
  const source = ctx!.client === "cli" ? "terminal" : "mobile";
  const meta = { request_id: perm.request_id, action: perm.action, command: perm.command, path: perm.path, status, decision, decided_by: ctx!.user.name };
  const res = await env.DB.batch([
    env.DB.prepare("UPDATE permissions SET status=?, decided_by=?, decided_at=? WHERE request_id=? AND user_id=? AND status='pending'").bind(status, ctx!.user.id, t, perm.request_id, perm.user_id),
    env.DB.prepare("UPDATE messages SET meta=json_set(meta,'$.status',?) WHERE id=?").bind(status, perm.message_id),
    env.DB.prepare("INSERT INTO messages(id,chat_id,user_id,role,content,kind,meta,source,author_id,created_at) VALUES(?,?,?,?,?,?,?,?,?,?) RETURNING seq").bind(id, perm.chat_id, perm.user_id, "event", status, "permission", JSON.stringify(meta), source, ctx!.user.id, t),
  ]);
  const seq = (res[2].results[0] as any).seq;
  const m = msgJson({ seq, id, chat_id: perm.chat_id, role: "event", content: status, kind: "permission", meta: JSON.stringify(meta), source, created_at: t });
  await emit(env, perm.user_id, "message", { chat_id: perm.chat_id, message: m });
  return json({ ok: true, request_id: perm.request_id, status, message: m });
});

// ---------- inbox (CLI remote control)
/** Highest message seq ever issued (sqlite_sequence survives deletions, unlike MAX(seq)). */
async function messagesHead(env: Env): Promise<number> {
  try {
    const r: any = await env.DB.prepare("SELECT seq AS s FROM sqlite_sequence WHERE name='messages'").first();
    if (r && typeof r.s === "number") return r.s;
  } catch {}
  const mx: any = await env.DB.prepare("SELECT MAX(seq) AS s FROM messages").first();
  return mx?.s || 0;
}
route("GET", "/api/inbox", async (_r, env, _p, url, ctx) => {
  const me = ctx!.user.id;
  const deviceId = url.searchParams.get("device_id") || "";
  const afterRaw = url.searchParams.get("after");
  const after = afterRaw ? Number(afterRaw) || 0 : 0;
  const t = now();
  // mark the polling device online (throttled)
  const devId = deviceId || ctx!.deviceId;
  await env.DB.prepare("UPDATE devices SET last_seen=? WHERE id=? AND user_id=? AND last_seen<?").bind(t, devId, me, t - 25_000).run();
  let cursor = after;
  let messages: any[] = [];
  if (after <= 0) {
    cursor = await messagesHead(env);
  } else {
    const q = deviceId
      ? env.DB.prepare("SELECT m.* FROM messages m JOIN chats c ON c.id=m.chat_id WHERE m.user_id=? AND m.seq>? AND m.source='mobile' AND (m.role='user' OR m.kind='permission') AND c.device_id=? ORDER BY m.seq ASC LIMIT 200").bind(me, after, deviceId)
      : env.DB.prepare("SELECT m.* FROM messages m WHERE m.user_id=? AND m.seq>? AND m.source='mobile' AND (m.role='user' OR m.kind='permission') ORDER BY m.seq ASC LIMIT 200").bind(me, after);
    messages = (await q.all()).results.map(msgJson);
    if (messages.length === 200) cursor = messages[messages.length - 1].seq;
    else {
      cursor = Math.max(after, await messagesHead(env));
    }
  }
  const permissions = messages.filter((m) => m.kind === "permission" && m.role === "event").map((m) => ({ request_id: m.meta.request_id, decision: m.meta.decision, status: m.meta.status, chat_id: m.chat_id }));
  const dueTasks = await env.DB.prepare(
    `UPDATE tasks SET status='delivered', delivered_at=?1, delivered_to=?2, updated_at=?1
     WHERE user_id=?3 AND run_at<=?1 AND (status='scheduled' OR (status='delivered' AND delivered_at<?4))
       AND (device_id IS NULL OR device_id=?2) RETURNING *`
  ).bind(t, devId, me, t - 10 * 60_000).all();
  const tasks = dueTasks.results.map(taskJson);
  for (const tk of tasks) await emit(env, me, "task", { action: "delivered", task: tk });
  return json({ cursor, messages, permissions, tasks, server_time: new Date(t).toISOString() });
});

// ---------- events long-poll
route("GET", "/api/events", async (_r, env, _p, url, ctx) => {
  const ids = await accessibleIds(env, ctx!.user.id);
  const afterRaw = url.searchParams.get("after");
  if (afterRaw === null || afterRaw === "" || afterRaw === "null") {
    const mx: any = await env.DB.prepare(`SELECT MAX(seq) AS s FROM events WHERE user_id IN (${ph(ids.length)})`).bind(...ids).first();
    return json({ cursor: mx?.s || 0, events: [] });
  }
  const after = Number(afterRaw) || 0;
  const wait = Math.min(25, Math.max(0, intParam(url, "timeout", 25))) * 1000;
  const start = now();
  while (true) {
    const r = await env.DB.prepare(`SELECT * FROM events WHERE user_id IN (${ph(ids.length)}) AND seq>? ORDER BY seq ASC LIMIT 200`).bind(...ids, after).all<any>();
    if (r.results.length) {
      return json({ cursor: r.results[r.results.length - 1].seq, events: r.results.map((e) => ({ seq: e.seq, type: e.type, data: parseJsonField(e.data, {}), created_at: iso(e.created_at) })) });
    }
    if (now() - start + 1500 > wait) return json({ cursor: after, events: [] });
    await new Promise((res) => setTimeout(res, 1500));
  }
});

// ---------- tasks
function parseRunAt(v: unknown): number {
  const s = str(v, "run_at", { max: 60 });
  const t = Date.parse(s);
  if (!Number.isFinite(t)) throw new HttpError(400, "invalid_input", "run_at must be ISO8601 (e.g. 2026-12-01T12:00:00+03:00)");
  return t;
}
function validTz(tz: string) {
  try { new Intl.DateTimeFormat("en", { timeZone: tz }); return true; } catch { return false; }
}
route("GET", "/api/tasks", async (_r, env, _p, url, ctx) => {
  const ids = await accessibleIds(env, ctx!.user.id);
  const st = url.searchParams.get("status");
  const r = await env.DB.prepare(`SELECT * FROM tasks WHERE user_id IN (${ph(ids.length)}) ${st ? "AND status=?" : ""} ORDER BY run_at ASC LIMIT 500`).bind(...ids, ...(st ? [st] : [])).all();
  return json(r.results.map(taskJson));
});
route("POST", "/api/tasks", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  await rateLimit(env, "tasks:" + ctx!.user.id, 60, 3600);
  const prompt = str(b.prompt, "prompt", { min: 1, max: 10000 });
  const runAt = parseRunAt(b.run_at);
  const repeat = oneOf(b.repeat, "repeat", REPEATS, "none");
  const tz = str(b.timezone, "timezone", { optional: true, max: 64 }) || "Europe/Istanbul";
  if (!validTz(tz)) throw new HttpError(400, "invalid_input", "Unknown timezone");
  let owner = ctx!.user.id;
  let chatId: string | null = null, deviceId: string | null = null;
  if (b.device_id) { const d = await getDeviceAccessible(env, ctx!, String(b.device_id)); deviceId = d.id; owner = d.user_id; }
  if (b.chat_id) { const c = await getChat(env, ctx!, String(b.chat_id)); chatId = c.id; owner = c.user_id; }
  const t = now();
  const task = { id: uuid(), user_id: owner, chat_id: chatId, device_id: deviceId, prompt, run_at: runAt, repeat, timezone: tz, status: "scheduled", run_count: 0, created_at: t, updated_at: t };
  await env.DB.prepare("INSERT INTO tasks(id,user_id,chat_id,device_id,prompt,run_at,repeat,timezone,status,created_at,updated_at) VALUES(?,?,?,?,?,?,?,?,?,?,?)")
    .bind(task.id, owner, chatId, deviceId, prompt, runAt, repeat, tz, "scheduled", t, t).run();
  await emit(env, owner, "task", { action: "created", task: taskJson(task) });
  return json(taskJson(task), 201);
});
async function getTask(env: Env, ctx: Ctx, id: string) {
  const ids = await accessibleIds(env, ctx.user.id);
  const tk: any = await env.DB.prepare(`SELECT * FROM tasks WHERE id=? AND user_id IN (${ph(ids.length)})`).bind(id, ...ids).first();
  if (!tk) throw new HttpError(404, "not_found", "Task not found");
  return tk;
}
route("GET", "/api/tasks/:id", async (_r, env, p, _u, ctx) => json(taskJson(await getTask(env, ctx!, p.id))));
route("PATCH", "/api/tasks/:id", async (req, env, p, _u, ctx) => {
  const tk = await getTask(env, ctx!, p.id);
  const b = await readJson(req);
  if (b.prompt !== undefined) tk.prompt = str(b.prompt, "prompt", { min: 1, max: 10000 });
  if (b.run_at !== undefined) { tk.run_at = parseRunAt(b.run_at); if (tk.status !== "paused") tk.status = "scheduled"; }
  if (b.repeat !== undefined) tk.repeat = oneOf(b.repeat, "repeat", REPEATS);
  if (b.timezone !== undefined) { tk.timezone = str(b.timezone, "timezone", { max: 64 }); if (!validTz(tk.timezone)) throw new HttpError(400, "invalid_input", "Unknown timezone"); }
  if (b.status !== undefined) tk.status = oneOf(b.status, "status", ["scheduled", "paused", "cancelled"] as const);
  tk.updated_at = now();
  await env.DB.prepare("UPDATE tasks SET prompt=?, run_at=?, repeat=?, timezone=?, status=?, updated_at=? WHERE id=?").bind(tk.prompt, tk.run_at, tk.repeat, tk.timezone, tk.status, tk.updated_at, tk.id).run();
  await emit(env, tk.user_id, "task", { action: "updated", task: taskJson(tk) });
  return json(taskJson(tk));
});
route("DELETE", "/api/tasks/:id", async (_r, env, p, _u, ctx) => {
  const tk = await getTask(env, ctx!, p.id);
  await env.DB.prepare("DELETE FROM tasks WHERE id=?").bind(tk.id).run();
  await emit(env, tk.user_id, "task", { action: "deleted", task_id: tk.id });
  return json({ ok: true });
});
route("POST", "/api/tasks/:id/ack", async (req, env, p, _u, ctx) => {
  const tk = await getTask(env, ctx!, p.id);
  const b = await readJson(req);
  const status = oneOf(b.status, "status", ["started", "done", "failed"] as const);
  const result = b.result == null ? null : String(b.result).slice(0, 8000);
  const t = now();
  if (status === "started") {
    tk.status = "running";
  } else {
    tk.run_count += 1;
    if (tk.repeat !== "none") {
      const step = tk.repeat === "daily" ? 86_400_000 : 7 * 86_400_000;
      while (tk.run_at <= t) tk.run_at += step;
      tk.status = "scheduled";
    } else tk.status = status;
  }
  tk.last_status = status;
  if (result !== null) tk.last_result = result;
  tk.updated_at = t;
  await env.DB.prepare("UPDATE tasks SET status=?, run_at=?, run_count=?, last_status=?, last_result=?, updated_at=? WHERE id=?").bind(tk.status, tk.run_at, tk.run_count, tk.last_status, tk.last_result ?? null, t, tk.id).run();
  await emit(env, tk.user_id, "task", { action: status, task: taskJson(tk) });
  return json(taskJson(tk));
});

// ---------- notifications
route("GET", "/api/notifications", async (_r, env, _p, url, ctx) => {
  const afterRaw = url.searchParams.get("after");
  let rows;
  if (afterRaw && afterRaw !== "null") {
    rows = (await env.DB.prepare("SELECT * FROM notifications WHERE user_id=? AND seq>? ORDER BY seq ASC LIMIT 100").bind(ctx!.user.id, Number(afterRaw) || 0).all()).results;
  } else {
    rows = (await env.DB.prepare("SELECT * FROM notifications WHERE user_id=? ORDER BY seq DESC LIMIT 50").bind(ctx!.user.id).all()).results.reverse();
  }
  return json(rows.map(notifJson));
});
route("POST", "/api/notifications/read-all", async (_r, env, _p, _u, ctx) => {
  await env.DB.prepare("UPDATE notifications SET read=1 WHERE user_id=?").bind(ctx!.user.id).run();
  return json({ ok: true });
});
route("POST", "/api/notifications/:id/read", async (_r, env, p, _u, ctx) => {
  const r = await env.DB.prepare("UPDATE notifications SET read=1 WHERE id=? AND user_id=?").bind(p.id, ctx!.user.id).run();
  if (!r.meta.changes) throw new HttpError(404, "not_found", "Notification not found");
  return json({ ok: true });
});

// ---------- memory & prompts
route("GET", "/api/memory", async (_r, env, _p, _u, ctx) => {
  const r = await env.DB.prepare("SELECT * FROM memory WHERE user_id=? ORDER BY updated_at DESC").bind(ctx!.user.id).all<any>();
  return json(r.results.map((m) => ({ id: m.id, key: m.key, value: m.value, created_at: iso(m.created_at), updated_at: iso(m.updated_at) })));
});
route("POST", "/api/memory", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const key = str(b.key, "key", { min: 1, max: 200 });
  const value = str(b.value, "value", { min: 1, max: 5000 });
  const cnt: any = await env.DB.prepare("SELECT COUNT(*) AS n FROM memory WHERE user_id=?").bind(ctx!.user.id).first();
  if (cnt.n >= 500) throw new HttpError(400, "limit_reached", "Memory is limited to 500 items");
  const t = now();
  const row: any = await env.DB.prepare("INSERT INTO memory(id,user_id,key,value,created_at,updated_at) VALUES(?,?,?,?,?,?) ON CONFLICT(user_id,key) DO UPDATE SET value=excluded.value, updated_at=excluded.updated_at RETURNING *")
    .bind(uuid(), ctx!.user.id, key, value, t, t).first();
  return json({ id: row.id, key: row.key, value: row.value, created_at: iso(row.created_at), updated_at: iso(row.updated_at) }, 201);
});
route("DELETE", "/api/memory/:id", async (_r, env, p, _u, ctx) => {
  const k = decodeURIComponent(p.id);
  const r = await env.DB.prepare("DELETE FROM memory WHERE user_id=? AND (id=? OR key=?)").bind(ctx!.user.id, k, k).run();
  if (!r.meta.changes) throw new HttpError(404, "not_found", "Memory item not found");
  return json({ ok: true });
});
const promptJson = (x: any) => ({ id: x.id, title: x.title, body: x.body, created_at: iso(x.created_at), updated_at: iso(x.updated_at) });
route("GET", "/api/prompts", async (_r, env, _p, _u, ctx) => {
  const r = await env.DB.prepare("SELECT * FROM prompts WHERE user_id=? ORDER BY updated_at DESC").bind(ctx!.user.id).all();
  return json(r.results.map(promptJson));
});
route("POST", "/api/prompts", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req);
  const title = str(b.title, "title", { min: 1, max: 200 });
  const body = str(b.body, "body", { min: 1, max: 20000 });
  const t = now();
  const x = { id: uuid(), title, body, created_at: t, updated_at: t };
  await env.DB.prepare("INSERT INTO prompts(id,user_id,title,body,created_at,updated_at) VALUES(?,?,?,?,?,?)").bind(x.id, ctx!.user.id, title, body, t, t).run();
  return json(promptJson(x), 201);
});
route("PATCH", "/api/prompts/:id", async (req, env, p, _u, ctx) => {
  const x: any = await env.DB.prepare("SELECT * FROM prompts WHERE id=? AND user_id=?").bind(p.id, ctx!.user.id).first();
  if (!x) throw new HttpError(404, "not_found", "Prompt not found");
  const b = await readJson(req);
  if (b.title !== undefined) x.title = str(b.title, "title", { min: 1, max: 200 });
  if (b.body !== undefined) x.body = str(b.body, "body", { min: 1, max: 20000 });
  x.updated_at = now();
  await env.DB.prepare("UPDATE prompts SET title=?, body=?, updated_at=? WHERE id=?").bind(x.title, x.body, x.updated_at, x.id).run();
  return json(promptJson(x));
});
route("DELETE", "/api/prompts/:id", async (_r, env, p, _u, ctx) => {
  const r = await env.DB.prepare("DELETE FROM prompts WHERE id=? AND user_id=?").bind(p.id, ctx!.user.id).run();
  if (!r.meta.changes) throw new HttpError(404, "not_found", "Prompt not found");
  return json({ ok: true });
});

// ---------- AI
route("POST", "/api/ai/chat", async (req, env, _p, _u, ctx) => {
  await rateLimit(env, "ai:" + ctx!.user.id, 60, 60);
  const b = await readJson(req);
  if (!Array.isArray(b.messages) || !b.messages.length) throw new HttpError(400, "invalid_input", "messages must be a non-empty array");
  if (b.messages.length > 400) throw new HttpError(400, "invalid_input", "too many messages (max 400)");
  let total = 0;
  const messages = b.messages.map((m: any, i: number) => {
    if (!m || typeof m !== "object") throw new HttpError(400, "invalid_input", `messages[${i}] must be an object`);
    const content = typeof m.content === "string" ? m.content : JSON.stringify(m.content ?? "");
    total += content.length;
    return { role: String(m.role || "user"), content };
  });
  if (total > 1_500_000) throw new HttpError(413, "payload_too_large", "messages too large");
  const u = ctx!.user;
  const prefs = parseJsonField(u.prefs, {});
  let sys = typeof b.system === "string" ? b.system : "";
  if (b.personalize !== false) {
    const lines = [`[QJC] Kullanıcının adı: ${u.name}. Gerektiğinde ona adıyla hitap et. Tercih edilen dil: ${prefs.lang === "en" ? "English" : "Türkçe"}.`];
    if (b.use_memory !== false) {
      const mem = await env.DB.prepare("SELECT key, value FROM memory WHERE user_id=? ORDER BY updated_at DESC LIMIT 20").bind(u.id).all<any>();
      if (mem.results.length) lines.push("Kullanıcının hatırlamanı istediği bilgiler:\n" + mem.results.map((m) => `- ${m.key}: ${m.value}`).join("\n"));
    }
    sys = sys ? sys + "\n\n" + lines.join("\n") : lines.join("\n");
  }
  const inp = { model: typeof b.model === "string" ? b.model : undefined, messages, system: sys, temperature: typeof b.temperature === "number" ? b.temperature : undefined, max_tokens: typeof b.max_tokens === "number" ? b.max_tokens : undefined };
  if (b.stream) return chatStream(env, inp);
  return json(await chatOnce(env, inp));
});
route("GET", "/api/ai/model", async (_r, env) => json({ active_model: await activeModel(env), default_model: env.DEFAULT_MODEL }), false);

// ---------- account
route("DELETE", "/api/account", async (req, env, _p, _u, ctx) => {
  const b = await readJson(req).catch(() => ({} as Record<string, any>));
  const u = ctx!.user;
  if (b.password !== undefined && !(await verifyPassword(String(b.password), u.pass_hash, u.pass_salt))) throw new HttpError(401, "invalid_credentials", "Password is incorrect");
  const id = u.id;
  const tables = ["sessions", "devices", "chats", "messages", "tasks", "notifications", "memory", "prompts", "pair_pins", "permissions", "password_resets", "events"];
  await env.DB.batch([
    ...tables.map((tb) => env.DB.prepare(`DELETE FROM ${tb} WHERE user_id=?`).bind(id)),
    env.DB.prepare("DELETE FROM qr_logins WHERE user_id=?").bind(id),
    env.DB.prepare("DELETE FROM links WHERE owner_id=? OR viewer_id=?").bind(id, id),
    env.DB.prepare("DELETE FROM users WHERE id=?").bind(id),
  ]);
  return json({ ok: true, deleted: true });
});

// ---------- admin (ops/testing): requires the ADMIN_KEY worker secret
route("POST", "/api/admin/cron", async (req, env) => {
  const k = typeof env.ADMIN_KEY === "string" ? env.ADMIN_KEY : "";
  if (!k || req.headers.get("x-admin-key") !== k) throw new HttpError(404, "not_found", "Endpoint not found");
  const { runCron } = await import("./cron");
  return json(await runCron(env));
}, false);

// ---------- skills, brain, releases (public)
route("GET", "/api/skills", async (_r, _e, _p, url) => json(listSkills(url.searchParams.get("category") || undefined)), false);
route("GET", "/api/skills/search", async (_r, _e, _p, url) => json(searchSkills(url.searchParams.get("q") || "")), false);
route("GET", "/api/skills/:slug", async (_r, _e, p) => {
  const s = findSkill(decodeURIComponent(p.slug));
  if (!s) throw new HttpError(404, "not_found", "Skill not found");
  return json({ ...s, markdown: s.body });
}, false);
route("GET", "/api/brain/releases", async (_r, env) => {
  const base = `${env.GITHUB_URL}/releases/download/${env.BRAIN_TAG}`;
  return json({
    tag: env.BRAIN_TAG,
    release_url: `${env.GITHUB_URL}/releases/tag/${env.BRAIN_TAG}`,
    assets: [
      { name: "QJar-Coder-Brain-Archive-3.7-30000.zip", url: `${base}/QJar-Coder-Brain-Archive-3.7-30000.zip`, size_mb: 71, kind: "brain-archive" },
      { name: "QJar-Coder-3.7-Pro-Max-108K-Agent-Training-Archive.zip", url: `${base}/QJar-Coder-3.7-Pro-Max-108K-Agent-Training-Archive.zip`, size_mb: 268, kind: "training-archive" },
    ],
  });
}, false);
route("GET", "/api/release/latest", async (_r, env) => json(await releaseInfo(env), 200, { "Cache-Control": "public, max-age=120" }), false);
route("GET", "/api/release/check", async (_r, env, _p, url) => json(await releaseCheck(env, url), 200, { "Cache-Control": "public, max-age=60" }), false);

// ------------------------------------------------------------------ dispatcher
export async function handleApi(req: Request, env: Env, url: URL, ec: ExecutionContext): Promise<Response> {
  if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: { "Access-Control-Allow-Origin": "*", "Access-Control-Allow-Methods": "GET,POST,PATCH,PUT,DELETE,OPTIONS", "Access-Control-Allow-Headers": "Authorization,Content-Type,Accept", "Access-Control-Max-Age": "86400" } });
  const path = url.pathname.replace(/\/+$/, "") || "/";
  try {
    let methodMismatch = false;
    for (const [method, re, handler, auth] of routes) {
      const m = path.match(re);
      if (!m) continue;
      if (method !== req.method && !(method === "GET" && req.method === "HEAD")) { methodMismatch = true; continue; }
      const ctx = auth ? await authenticate(req, env) : null;
      return await (handler as any)(req, env, m.groups || {}, url, ctx, ec);
    }
    if (methodMismatch) return errorResponse(405, "method_not_allowed", "Method not allowed");
    return errorResponse(404, "not_found", "Endpoint not found");
  } catch (e: any) {
    if (e instanceof HttpError) {
      const headers: Record<string, string> = e.status === 429 && e.extra?.retry_after ? { "Retry-After": String(e.extra.retry_after) } : {};
      return errorResponse(e.status, e.code, e.message, e.extra || {}, headers);
    }
    console.error("api error", e?.stack || e);
    return errorResponse(500, "internal", "Internal server error");
  }
}

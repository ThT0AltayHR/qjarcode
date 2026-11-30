import { chatOnce } from "./ai";
import { Env, iso, now, parseJsonField, uuid } from "./util";

const MAX_PER_DAY = 3;
const MIN_GAP_MS = 4 * 3600_000;
const USERS_PER_RUN = 20;

/** Housekeeping + personalised AI notifications. Runs every 30 minutes. */
export async function runCron(env: Env): Promise<{ cleaned: boolean; notified: number }> {
  const t = now();
  await env.DB.batch([
    env.DB.prepare("DELETE FROM qr_logins WHERE expires_at < ?").bind(t - 3600_000),
    env.DB.prepare("DELETE FROM pair_pins WHERE expires_at < ?").bind(t - 3600_000),
    env.DB.prepare("DELETE FROM events WHERE created_at < ?").bind(t - 3 * 86_400_000),
    env.DB.prepare("DELETE FROM rate_limits WHERE reset_at < ?").bind(t - 60_000),
    env.DB.prepare("DELETE FROM password_resets WHERE expires_at < ?").bind(t - 86_400_000),
    env.DB.prepare("DELETE FROM sessions WHERE expires_at < ?").bind(t),
  ]);

  // Users with activity in the last 48h (messages or tasks).
  const since = t - 48 * 3600_000;
  const active = await env.DB.prepare(
    `SELECT DISTINCT user_id FROM (
       SELECT user_id FROM messages WHERE created_at > ?1
       UNION SELECT user_id FROM tasks WHERE updated_at > ?1)
     LIMIT 200`
  ).bind(since).all<{ user_id: string }>();

  const dayStart = t - 24 * 3600_000;
  let notified = 0;
  for (const { user_id } of active.results) {
    if (notified >= USERS_PER_RUN) break;
    const stats: any = await env.DB.prepare("SELECT COUNT(*) AS n, MAX(created_at) AS last FROM notifications WHERE user_id=? AND kind='ai' AND created_at>?").bind(user_id, dayStart).first();
    if (stats.n >= MAX_PER_DAY || (stats.last && t - stats.last < MIN_GAP_MS)) continue;
    const user: any = await env.DB.prepare("SELECT id, name, prefs FROM users WHERE id=?").bind(user_id).first();
    if (!user) continue;
    const prefs = parseJsonField(user.prefs, {});
    if (prefs.notifications === false) continue;
    const en = prefs.lang === "en";
    const chats = await env.DB.prepare("SELECT title, last_message, updated_at FROM chats WHERE user_id=? ORDER BY updated_at DESC LIMIT 5").bind(user_id).all<any>();
    const tasks = await env.DB.prepare("SELECT prompt, run_at, status FROM tasks WHERE user_id=? ORDER BY updated_at DESC LIMIT 5").bind(user_id).all<any>();
    const recent = await env.DB.prepare("SELECT title, body FROM notifications WHERE user_id=? ORDER BY seq DESC LIMIT 3").bind(user_id).all<any>();
    if (!chats.results.length && !tasks.results.length) continue;
    const ctxText = [
      "Son sohbetler:",
      ...chats.results.map((c) => `- "${c.title}" (son: ${String(c.last_message || "").slice(0, 120)}; ${iso(c.updated_at)})`),
      "Görevler:",
      ...tasks.results.map((x) => `- ${String(x.prompt).slice(0, 120)} [${x.status}, ${iso(x.run_at)}]`),
      "Daha önce gönderilen bildirimler (tekrar etme):",
      ...recent.results.map((n) => `- ${n.title}: ${n.body}`),
    ].join("\n");
    try {
      const r = await chatOnce(env, {
        system: `You write ONE short, warm, personal push notification for a coding-assistant app called QJarCode (QJC). Address the user by name (${user.name}). Language: ${en ? "English" : "Turkish"}. Base it on their recent activity, e.g. offering to continue yesterday's model training or a task. Max 140 characters for body, max 40 for title. No emojis overload (at most one). Reply ONLY with JSON: {"title":"...","body":"..."}.`,
        messages: [{ role: "user", content: ctxText }],
        temperature: 0.8,
      });
      const m = r.text.match(/\{[\s\S]*\}/);
      if (!m) continue;
      const j = JSON.parse(m[0]);
      const title = String(j.title || "").slice(0, 60).trim();
      const body = String(j.body || "").slice(0, 200).trim();
      if (!title || !body) continue;
      const id = uuid();
      const ct = now();
      const row = await env.DB.prepare("INSERT INTO notifications(id,user_id,title,body,kind,created_at) VALUES(?,?,?,?,'ai',?) RETURNING seq").bind(id, user_id, title, body, ct).first<{ seq: number }>();
      await env.DB.prepare("INSERT INTO events(user_id,type,data,created_at) VALUES(?,?,?,?)").bind(user_id, "notification", JSON.stringify({ id, seq: row!.seq, title, body, kind: "ai", read: false, created_at: iso(ct) }), ct).run();
      notified++;
    } catch (e) {
      console.error("notification failed", user_id, e);
    }
  }
  return { cleaned: true, notified };
}

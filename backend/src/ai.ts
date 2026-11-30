import { Env, HttpError } from "./util";

const GEMINI = "https://generativelanguage.googleapis.com/v1beta";
const MODEL_RE = /^[a-z0-9][a-z0-9.\-]{1,80}$/i;

let rr = Math.floor(Math.random() * 15);
let cachedModel: { model: string; at: number } | null = null;

export function geminiKeys(env: Env): string[] {
  const keys: string[] = [];
  for (let i = 1; i <= 15; i++) {
    const k = env[`GEMINI_KEY_${i}`];
    if (typeof k === "string" && k.trim()) keys.push(k.trim());
  }
  return keys;
}

/** Keys ordered round-robin starting from a rotating offset. */
function keyOrder(env: Env): string[] {
  const keys = geminiKeys(env);
  if (!keys.length) throw new HttpError(503, "ai_unavailable", "AI keys are not configured on the server");
  rr = (rr + 1) % keys.length;
  return [...keys.slice(rr), ...keys.slice(0, rr)];
}

export async function activeModel(env: Env): Promise<string> {
  if (cachedModel && Date.now() - cachedModel.at < 5 * 60_000) return cachedModel.model;
  const m = (await env.KV.get("active_model")) || env.DEFAULT_MODEL;
  cachedModel = { model: m, at: Date.now() };
  return m;
}

function versionScore(name: string): number {
  const m = name.match(/gemini-(\d+)(?:\.(\d+))?/);
  if (!m) return 0;
  return Number(m[1]) * 100 + Number(m[2] || 0);
}

/** Lists models and picks the newest free flash-lite (else flash) model that supports generateContent. */
export async function resolveFallbackModel(env: Env, exclude: string[] = []): Promise<string | null> {
  const keys = keyOrder(env);
  for (const key of keys.slice(0, 4)) {
    const r = await fetch(`${GEMINI}/models?pageSize=1000`, { headers: { "x-goog-api-key": key } });
    if (!r.ok) continue;
    const j: any = await r.json();
    const models: string[] = (j.models || [])
      .filter((m: any) => (m.supportedGenerationMethods || []).includes("generateContent"))
      .map((m: any) => String(m.name || "").replace(/^models\//, ""))
      .filter((n: string) => /^gemini-/.test(n) && !/(tts|image|live|audio|embedding|robotics|computer|exp-|thinking)/.test(n))
      .filter((n: string) => !exclude.includes(n));
    const pick = (re: RegExp) => {
      const c = models.filter((n) => re.test(n));
      c.sort((a, b) => {
        const d = versionScore(b) - versionScore(a);
        if (d) return d;
        const pa = /preview/.test(a) ? 1 : 0, pb = /preview/.test(b) ? 1 : 0;
        if (pa !== pb) return pa - pb; // stable first
        const la = /latest/.test(a) ? 0 : 1, lb = /latest/.test(b) ? 0 : 1;
        if (la !== lb) return la - lb;
        return a.length - b.length;
      });
      return c[0] || null;
    };
    return pick(/flash-lite/) || pick(/flash/) || null;
  }
  return null;
}

export interface ChatInput {
  model?: string;
  messages: { role: string; content: string }[];
  system?: string;
  temperature?: number;
  max_tokens?: number;
}

function buildBody(inp: ChatInput) {
  const sys: string[] = [];
  if (inp.system) sys.push(inp.system);
  const contents: any[] = [];
  for (const m of inp.messages) {
    const text = String(m.content ?? "");
    if (m.role === "system") { sys.push(text); continue; }
    const role = m.role === "assistant" || m.role === "model" ? "model" : "user";
    const prev = contents[contents.length - 1];
    if (prev && prev.role === role) prev.parts.push({ text });
    else contents.push({ role, parts: [{ text: m.role === "tool" ? `[tool result]\n${text}` : text }] });
  }
  if (!contents.length) contents.push({ role: "user", parts: [{ text: "" }] });
  const body: any = { contents, generationConfig: {} as any };
  if (sys.length) body.systemInstruction = { parts: [{ text: sys.join("\n\n") }] };
  if (typeof inp.temperature === "number") body.generationConfig.temperature = Math.max(0, Math.min(2, inp.temperature));
  if (typeof inp.max_tokens === "number" && inp.max_tokens > 0) body.generationConfig.maxOutputTokens = Math.min(65536, Math.floor(inp.max_tokens));
  return body;
}

function isModelMissing(status: number, text: string) {
  return status === 404 || (status === 400 && /not found|deprecated|not supported|is not available|unknown model/i.test(text));
}

/** Calls Gemini with key rotation and model fallback. Returns the upstream Response (ok) plus the model used. */
async function callGemini(env: Env, inp: ChatInput, stream: boolean): Promise<{ res: Response; model: string }> {
  const explicit = inp.model && MODEL_RE.test(inp.model) ? inp.model : null;
  let model = explicit || (await activeModel(env));
  const body = JSON.stringify(buildBody(inp));
  const tried: string[] = [];
  let lastErr = "";
  let lastStatus = 502;
  for (let attempt = 0; attempt < 3; attempt++) {
    tried.push(model);
    let missing = false;
    for (const key of keyOrder(env)) {
      const url = `${GEMINI}/models/${encodeURIComponent(model)}:${stream ? "streamGenerateContent?alt=sse" : "generateContent"}`;
      const res = await fetch(url, { method: "POST", headers: { "Content-Type": "application/json", "x-goog-api-key": key }, body });
      if (res.ok) return { res, model };
      const text = await res.text();
      lastErr = text.slice(0, 400);
      lastStatus = res.status;
      if (isModelMissing(res.status, text)) { missing = true; break; }
      if (res.status === 429 || res.status >= 500 || res.status === 403 || (res.status === 400 && /API key|API_KEY/i.test(text))) continue; // next key
      // other client errors are the caller's fault: stop
      throw new HttpError(res.status === 400 ? 400 : 502, "ai_error", "Gemini error: " + lastErr);
    }
    if (!missing) break;
    if (explicit && attempt === 0) {
      // explicit model missing: fall back to the active model
      const am = await activeModel(env);
      if (!tried.includes(am)) { model = am; continue; }
    }
    const fb = await resolveFallbackModel(env, tried);
    if (!fb) break;
    model = fb;
    await env.KV.put("active_model", fb);
    cachedModel = { model: fb, at: Date.now() };
  }
  if (lastStatus === 429) throw new HttpError(429, "ai_quota", "All AI keys are rate-limited right now. Please retry shortly.");
  throw new HttpError(502, "ai_error", "AI upstream failed: " + lastErr);
}

function extractText(j: any): string {
  const parts = j?.candidates?.[0]?.content?.parts || [];
  return parts.filter((p: any) => typeof p.text === "string" && !p.thought).map((p: any) => p.text).join("");
}

export async function chatOnce(env: Env, inp: ChatInput) {
  const { res, model } = await callGemini(env, inp, false);
  const j: any = await res.json();
  const text = extractText(j);
  const u = j.usageMetadata || {};
  return {
    text,
    content: text,
    model,
    finish_reason: j?.candidates?.[0]?.finishReason || null,
    usage: { prompt_tokens: u.promptTokenCount || 0, completion_tokens: u.candidatesTokenCount || 0, total_tokens: u.totalTokenCount || 0 },
  };
}

export async function chatStream(env: Env, inp: ChatInput): Promise<Response> {
  const { res, model } = await callGemini(env, inp, true);
  const enc = new TextEncoder();
  const dec = new TextDecoder();
  const { readable, writable } = new TransformStream();
  const writer = writable.getWriter();
  (async () => {
    const reader = res.body!.getReader();
    let buf = "";
    const handle = async (line: string) => {
      const l = line.trim();
      if (!l.startsWith("data:")) return;
      const payload = l.slice(5).trim();
      if (!payload || payload === "[DONE]") return;
      try {
        const t = extractText(JSON.parse(payload));
        if (t) await writer.write(enc.encode(`data: ${JSON.stringify({ delta: t })}\n\n`));
      } catch {}
    };
    try {
      while (true) {
        const { done, value } = await reader.read();
        if (done) break;
        buf += dec.decode(value, { stream: true });
        let i;
        while ((i = buf.indexOf("\n")) >= 0) {
          const line = buf.slice(0, i);
          buf = buf.slice(i + 1);
          await handle(line);
        }
      }
      if (buf) await handle(buf);
    } catch (e: any) {
      await writer.write(enc.encode(`data: ${JSON.stringify({ error: { code: "stream_error", message: String(e?.message || e) } })}\n\n`));
    }
    await writer.write(enc.encode("data: [DONE]\n\n"));
    await writer.close();
  })();
  return new Response(readable, {
    headers: {
      "Content-Type": "text/event-stream; charset=utf-8",
      "Cache-Control": "no-cache, no-transform",
      "X-QJC-Model": model,
      "Access-Control-Allow-Origin": "*",
      "Access-Control-Expose-Headers": "X-QJC-Model",
    },
  });
}

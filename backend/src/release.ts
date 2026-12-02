import { Env, HttpError } from "./util";

export interface ReleaseInfo {
  cli_version: string;
  apk_version: string;
  apk_version_code: number | null;
  apk_url: string;
  apk_sha256: string | null;
  apk_size: number | null;
  changelog_tr: string;
  changelog_en: string;
  min_supported_cli: string | null;
  min_supported_apk_code: number | null;
  pypi_url: string;
  github_url: string;
  /** Friendly site URL that 302-redirects to apk_url (always the latest build). */
  apk_download_page: string;
  source: string;
  checked_at: string;
}

const CACHE_TTL = 600; // 10 min
const MISS_TTL = 60; // no APK release found yet → re-check soon
const LAST_GOOD_KEY = "release_upstream_last";
let mem: { at: number; data: Partial<ReleaseInfo> } | null = null;

/** Compare dotted versions ("1.2.10" vs "1.2.9"); non-numeric parts compared lexically. */
export function cmpVersion(a: string, b: string): number {
  const pa = String(a || "0").replace(/^v/i, "").split(/[+]/)[0].split(/[.\-]/);
  const pb = String(b || "0").replace(/^v/i, "").split(/[+]/)[0].split(/[.\-]/);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const x = pa[i] ?? "0", y = pb[i] ?? "0";
    const nx = Number(x), ny = Number(y);
    if (Number.isFinite(nx) && Number.isFinite(ny)) { if (nx !== ny) return nx > ny ? 1 : -1; }
    else if (x !== y) return x > y ? 1 : -1;
  }
  return 0;
}

function splitChangelog(body: string): { tr: string; en: string } {
  const b = (body || "").trim();
  const trM = b.match(/(?:^|\n)#+\s*(?:TR|Türkçe)[^\n]*\n([\s\S]*?)(?=\n#+\s*(?:EN|English)|$)/i);
  const enM = b.match(/(?:^|\n)#+\s*(?:EN|English)[^\n]*\n([\s\S]*?)(?=\n#+\s*(?:TR|Türkçe)|$)/i);
  return { tr: (trM?.[1] || b).trim().slice(0, 4000), en: (enM?.[1] || b).trim().slice(0, 4000) };
}

/** Pulls latest release data from GitHub releases + PyPI JSON. Cached 10 min (Cache API + isolate memory, no KV writes). */
async function upstream(env: Env): Promise<Partial<ReleaseInfo>> {
  if (mem && Date.now() - mem.at < (mem.data.apk_url ? CACHE_TTL : MISS_TTL) * 1000) return mem.data;
  const cacheKey = new Request("https://qjc-cache.internal/release-upstream-v2");
  const cache = (caches as any).default as Cache;
  try {
    const hit = await cache.match(cacheKey);
    if (hit) { const data = await hit.json<Partial<ReleaseInfo>>(); mem = { at: Date.now(), data }; return data; }
  } catch {}
  const data: Partial<ReleaseInfo> = {};
  const repo = env.GITHUB_URL.replace(/^https:\/\/github\.com\//, "").replace(/\/$/, "");
  // 1) release.json attached to the latest release (served by GitHub's download CDN,
  //    not subject to the 60 req/h unauthenticated API limit shared by Worker egress IPs).
  const manifest = fetch(`${env.GITHUB_URL.replace(/\/$/, "")}/releases/latest/download/release.json`, { headers: { "User-Agent": "qjc-worker" }, redirect: "follow" })
    .then(async (r) => {
      if (!r.ok) return false;
      const m: any = await r.json();
      if (!m || !m.url || !/^https:\/\//.test(String(m.url))) return false;
      data.apk_version = String(m.version || "").replace(/^v/i, "");
      if (Number.isFinite(Number(m.version_code))) data.apk_version_code = Number(m.version_code);
      data.apk_url = String(m.url);
      if (Number.isFinite(Number(m.size))) data.apk_size = Number(m.size);
      if (/^[0-9a-f]{64}$/i.test(String(m.sha256 || ""))) data.apk_sha256 = String(m.sha256).toLowerCase();
      if (m.min_supported_apk_code != null) data.min_supported_apk_code = Number(m.min_supported_apk_code);
      if (m.min_supported_cli) data.min_supported_cli = String(m.min_supported_cli);
      if (m.changelog_tr) data.changelog_tr = String(m.changelog_tr).slice(0, 4000);
      if (m.changelog_en) data.changelog_en = String(m.changelog_en).slice(0, 4000);
      return true;
    }).catch(() => false);
  // 2) GitHub releases API (fallback when no release.json is attached).
  const gh = manifest.then((ok) => ok ? undefined : fetch(`https://api.github.com/repos/${repo}/releases?per_page=20`, { headers: { "User-Agent": "qjc-worker", Accept: "application/vnd.github+json" } })
    .then(async (r) => {
      if (!r.ok) return;
      const list: any[] = await r.json();
      const rel = list.find((x) => !x.draft && (x.assets || []).some((a: any) => /\.apk$/i.test(a.name)));
      if (!rel) return;
      const apk = rel.assets.find((a: any) => a.name === "QJarCode.apk") || rel.assets.find((a: any) => /\.apk$/i.test(a.name));
      const tag = String(rel.tag_name || "");
      const ver = tag.replace(/^(v|apk-|mobile-|app-)/i, "");
      const body = String(rel.body || "");
      const codeM = tag.match(/\+(\d+)$/) || body.match(/version[_ ]?code\s*[:=]\s*(\d+)/i);
      const shaM = (apk?.digest && String(apk.digest).match(/^sha256:([0-9a-f]{64})$/i)) || body.match(/sha256\s*[:=]\s*`?([0-9a-f]{64})/i);
      const minM = body.match(/min[_ ]supported[_ ]apk[_ ]code\s*[:=]\s*(\d+)/i);
      const minCli = body.match(/min[_ ]supported[_ ]cli\s*[:=]\s*`?([0-9][0-9.]*)/i);
      data.apk_version = ver.split("+")[0];
      if (codeM) data.apk_version_code = Number(codeM[1]);
      data.apk_url = apk.browser_download_url;
      data.apk_size = apk.size ?? null;
      if (shaM) data.apk_sha256 = shaM[1].toLowerCase();
      if (minM) data.min_supported_apk_code = Number(minM[1]);
      if (minCli) data.min_supported_cli = minCli[1];
      const cl = splitChangelog(body);
      data.changelog_tr = cl.tr;
      data.changelog_en = cl.en;
    }).catch(() => {}));
  const pypi = fetch("https://pypi.org/pypi/qjarcode/json", { headers: { "User-Agent": "qjc-worker" } })
    .then(async (r) => { if (r.ok) { const j: any = await r.json(); if (j?.info?.version) data.cli_version = String(j.info.version); } })
    .catch(() => {});
  await Promise.all([gh, pypi]);
  // GitHub's unauthenticated API is rate limited per (shared) egress IP. Keep the
  // last good APK release in KV and fall back to it, so a rate-limited lookup never
  // regresses the site/app to the wrangler.toml defaults. Written only on change.
  const APK_KEYS = ["apk_version", "apk_version_code", "apk_url", "apk_size", "apk_sha256", "min_supported_apk_code", "min_supported_cli", "changelog_tr", "changelog_en"] as const;
  try {
    const last = (await env.KV.get(LAST_GOOD_KEY, "json")) as Partial<ReleaseInfo> | null;
    if (data.apk_url) {
      const snap: any = {};
      for (const k of APK_KEYS) if ((data as any)[k] !== undefined) snap[k] = (data as any)[k];
      if (!last || JSON.stringify(last) !== JSON.stringify(snap)) await env.KV.put(LAST_GOOD_KEY, JSON.stringify(snap));
    } else if (last) {
      for (const k of APK_KEYS) if ((last as any)[k] !== undefined && (data as any)[k] === undefined) (data as any)[k] = (last as any)[k];
    }
  } catch {}
  mem = { at: Date.now(), data };
  try {
    await cache.put(cacheKey, new Response(JSON.stringify(data), { headers: { "Content-Type": "application/json", "Cache-Control": `max-age=${data.apk_url ? CACHE_TTL : MISS_TTL}` } }));
  } catch {}
  return data;
}

export async function releaseInfo(env: Env): Promise<ReleaseInfo> {
  const base: ReleaseInfo = {
    cli_version: env.CLI_VERSION, apk_version: env.APK_VERSION, apk_version_code: env.APK_VERSION_CODE ? Number(env.APK_VERSION_CODE) : null, apk_url: env.APK_URL,
    apk_sha256: null, apk_size: null, changelog_tr: "", changelog_en: "", min_supported_cli: null, min_supported_apk_code: null,
    pypi_url: env.PYPI_URL, github_url: env.GITHUB_URL, apk_download_page: String(env.SITE_URL || "").replace(/\/$/, "") + "/indir/apk", source: "defaults", checked_at: new Date().toISOString(),
  };
  let kv: Record<string, unknown> | null = null;
  try { kv = (await env.KV.get("release", "json")) as any; } catch {}
  const up = await upstream(env).catch(() => ({}));
  const out: any = { ...base };
  const sources: string[] = [];
  for (const [k, v] of Object.entries(up)) if (v !== undefined && v !== null && v !== "") { out[k] = v; if (!sources.includes("upstream")) sources.push("upstream"); }
  // Newer-of: never let upstream regress below configured defaults
  if (cmpVersion(base.cli_version, out.cli_version) > 0) out.cli_version = base.cli_version;
  if (kv && typeof kv === "object") { for (const [k, v] of Object.entries(kv)) if (v !== undefined) out[k] = v; sources.push("kv"); }
  out.source = sources.length ? sources.join("+") : "defaults";
  return out as ReleaseInfo;
}

export async function releaseCheck(env: Env, url: URL) {
  const platform = (url.searchParams.get("platform") || "").toLowerCase();
  if (!["cli", "android"].includes(platform)) throw new HttpError(400, "invalid_input", "platform must be cli or android");
  const version = (url.searchParams.get("version") || "").trim();
  if (!version || version.length > 40) throw new HttpError(400, "invalid_input", "version is required");
  const r = await releaseInfo(env);
  if (platform === "cli") {
    const update = cmpVersion(r.cli_version, version) > 0;
    const mandatory = !!(r.min_supported_cli && cmpVersion(r.min_supported_cli, version) > 0);
    return {
      platform, current: version, latest: r.cli_version, update_available: update, mandatory: update && mandatory,
      changelog_tr: r.changelog_tr, changelog_en: r.changelog_en, pypi_url: r.pypi_url,
      install_command: "python -m pip install -U qjarcode", min_supported: r.min_supported_cli,
    };
  }
  // android: `version` may be a versionCode ("7"), a versionName ("1.0.2") or "1.0.2+7"
  const codeM = version.match(/^(\d+)$/) || version.match(/\+(\d+)$/);
  const curCode = codeM ? Number(codeM[1]) : null;
  const curName = /^\d+$/.test(version) ? null : version.split("+")[0];
  let update: boolean;
  if (curCode !== null && r.apk_version_code != null) update = r.apk_version_code > curCode;
  else if (curName) update = cmpVersion(r.apk_version, curName) > 0;
  else update = false;
  const mandatory = update && curCode !== null && r.min_supported_apk_code != null && curCode < r.min_supported_apk_code;
  return {
    platform, current: version, latest: r.apk_version, latest_version_code: r.apk_version_code, update_available: update, mandatory,
    apk_url: r.apk_url, apk_sha256: r.apk_sha256, apk_size: r.apk_size, changelog_tr: r.changelog_tr, changelog_en: r.changelog_en,
    min_supported_code: r.min_supported_apk_code,
  };
}

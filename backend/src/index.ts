import { handleApi } from "./api";
import { runCron } from "./cron";
import { Env } from "./util";
import { releaseInfo } from "./release";
import { STATIC } from "./generated/static";
import { Lang, PAGES } from "./site/layout";
import {
  accountPage, docPage, docsIndex, downloadPage, featuresPage, homePage, legalPage, loginPage, manifest, mobilePage,
  notFoundPage, resetPage, signupPage, sitemap, skillPage, skillsIndex, trainingPage, robots,
} from "./site/pages";

const SECURITY_HEADERS: Record<string, string> = {
  "X-Content-Type-Options": "nosniff",
  "Referrer-Policy": "strict-origin-when-cross-origin",
  "X-Frame-Options": "DENY",
  "Permissions-Policy": "camera=(), microphone=(), geolocation=()",
  "Strict-Transport-Security": "max-age=31536000; includeSubDomains",
};

function html(body: string, status = 200): Response {
  return new Response(body, { status, headers: { "Content-Type": "text/html; charset=utf-8", "Cache-Control": "public, max-age=300", ...SECURITY_HEADERS } });
}

const APK_PATHS = new Set(["/indir/apk", "/download/apk", "/mobil/apk", "/mobile/apk", "/apk", "/qjarcode.apk", "/en/download/apk"]);

// path -> [pageKey, lang]
const PAGE_BY_PATH = new Map<string, [string, Lang]>();
for (const [k, v] of Object.entries(PAGES)) {
  PAGE_BY_PATH.set(v.tr, [k, "tr"]);
  PAGE_BY_PATH.set(v.en, [k, "en"]);
}

async function site(req: Request, env: Env, url: URL): Promise<Response> {
  let path = decodeURIComponent(url.pathname);
  if (path.length > 1 && path.endsWith("/")) return Response.redirect(url.origin + path.replace(/\/+$/, "") + url.search, 301);
  if (path === "/sitemap.xml") return new Response(sitemap(env), { headers: { "Content-Type": "application/xml; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
  if (path === "/robots.txt") return new Response(robots(env), { headers: { "Content-Type": "text/plain; charset=utf-8", "Cache-Control": "public, max-age=3600" } });
  if (path === "/manifest.webmanifest") return new Response(JSON.stringify(manifest()), { headers: { "Content-Type": "application/manifest+json", "Cache-Control": "public, max-age=86400" } });
  if (path === "/favicon.ico") return Response.redirect(url.origin + "/img/fav64.png", 301);
  if (path === "/en/") return Response.redirect(url.origin + "/en", 301);
  // Friendly APK links → latest GitHub release asset (resolved from /api/release/latest data).
  if (APK_PATHS.has(path.toLowerCase())) {
    let target = env.APK_URL;
    try { const rel = await releaseInfo(env); if (rel.apk_url && /^https:\/\//.test(rel.apk_url)) target = rel.apk_url; } catch {}
    return new Response(null, { status: 302, headers: { Location: target, "Cache-Control": "no-store", "X-Robots-Tag": "noindex", ...SECURITY_HEADERS } });
  }

  const hit = PAGE_BY_PATH.get(path);
  if (hit) {
    const [key, L] = hit;
    switch (key) {
      case "home": return html(await homePage(env, L));
      case "features": return html(await featuresPage(env, L));
      case "download": return html(await downloadPage(env, L));
      case "docs": return html(docsIndex(env, L));
      case "skills": return html(skillsIndex(env, L));
      case "mobile": return html(await mobilePage(env, L));
      case "training": return html(trainingPage(env, L));
      case "login": return html(loginPage(env, L));
      case "signup": return html(signupPage(env, L));
      case "account": return html(accountPage(env, L));
      case "reset": return html(resetPage(env, L));
      case "privacy": case "terms": case "license": return html(legalPage(env, L, key));
    }
  }
  let m = path.match(/^\/(belgeler|docs)\/([a-z0-9-]+)$/);
  if (m) {
    const L: Lang = m[1] === "docs" ? "en" : "tr";
    const out = docPage(env, L, m[2]);
    if (out) return html(out);
  }
  m = path.match(/^\/(skilller|skills)\/([a-z0-9-]+)$/);
  if (m) {
    const L: Lang = m[1] === "skills" ? "en" : "tr";
    const out = skillPage(env, L, m[2]);
    if (out) return html(out);
  }
  const L: Lang = /^\/(en|features|download|docs|skills|mobile|model-training|login|signup|account|privacy|terms|license)\b/.test(path) ? "en" : "tr";
  return html(notFoundPage(env, L, path), 404);
}

export default {
  async fetch(req: Request, env: Env, ctx: ExecutionContext): Promise<Response> {
    const url = new URL(req.url);
    if (url.pathname === "/api" || url.pathname.startsWith("/api/")) return handleApi(req, env, url, ctx);
    if (req.method !== "GET" && req.method !== "HEAD") return new Response("Method not allowed", { status: 405 });
    const st = STATIC[url.pathname];
    if (st) {
      const immutable = url.pathname.startsWith("/img/");
      return new Response(st[0], { headers: { "Content-Type": st[1], "Cache-Control": immutable ? "public, max-age=604800" : "public, max-age=3600", "Access-Control-Allow-Origin": "*", "X-Content-Type-Options": "nosniff" } });
    }
    try {
      return await site(req, env, url);
    } catch (e: any) {
      console.error("site error", e?.stack || e);
      return new Response("Internal error", { status: 500 });
    }
  },
  async scheduled(_ev: ScheduledController, env: Env, ctx: ExecutionContext) {
    ctx.waitUntil(runCron(env).then((r) => console.log("cron", JSON.stringify(r))));
  },
} satisfies ExportedHandler<Env>;

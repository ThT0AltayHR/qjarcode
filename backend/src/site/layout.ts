import { escapeHtml } from "../util";

export type Lang = "tr" | "en";

export const PAGES: Record<string, { tr: string; en: string }> = {
  home: { tr: "/", en: "/en" },
  features: { tr: "/ozellikler", en: "/features" },
  download: { tr: "/indir", en: "/download" },
  docs: { tr: "/belgeler", en: "/docs" },
  skills: { tr: "/skilller", en: "/skills" },
  mobile: { tr: "/mobil", en: "/mobile" },
  training: { tr: "/model-egitimi", en: "/model-training" },
  login: { tr: "/giris", en: "/login" },
  signup: { tr: "/kayit", en: "/signup" },
  account: { tr: "/hesap", en: "/account" },
  reset: { tr: "/sifre-sifirla", en: "/reset-password" },
  privacy: { tr: "/gizlilik", en: "/privacy" },
  terms: { tr: "/kosullar", en: "/terms" },
  license: { tr: "/lisans", en: "/license" },
};
export const href = (key: string, lang: Lang) => PAGES[key][lang];

export const ICONS: Record<string, string> = {
  terminal: '<path d="m4 17 6-6-6-6"/><path d="M12 19h8"/>',
  cpu: '<rect x="5" y="5" width="14" height="14" rx="2"/><rect x="9" y="9" width="6" height="6"/><path d="M9 1v3M15 1v3M9 20v3M15 20v3M20 9h3M20 14h3M1 9h3M1 14h3"/>',
  phone: '<rect x="6" y="2" width="12" height="20" rx="3"/><path d="M11 18h2"/>',
  puzzle: '<path d="M19.4 13.3a2.3 2.3 0 1 0 0-2.6V7a1 1 0 0 0-1-1h-3.7a2.3 2.3 0 1 0-2.6 0H8.4a1 1 0 0 0-1 1v3.7a2.3 2.3 0 1 1 0 2.6V17a1 1 0 0 0 1 1h3.7a2.3 2.3 0 1 1 2.6 0h3.7a1 1 0 0 0 1-1z"/>',
  users: '<circle cx="9" cy="8" r="4"/><path d="M2 21a7 7 0 0 1 14 0"/><circle cx="17" cy="7" r="3"/><path d="M22 19a5 5 0 0 0-6-5"/>',
  clock: '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
  qr: '<rect x="3" y="3" width="7" height="7" rx="1"/><rect x="14" y="3" width="7" height="7" rx="1"/><rect x="3" y="14" width="7" height="7" rx="1"/><path d="M14 14h3v3h-3zM20 14v.01M17 20h4M20 17v4"/>',
  shield: '<path d="M12 22s8-4 8-10V5l-8-3-8 3v7c0 6 8 10 8 10z"/><path d="m9 12 2 2 4-4"/>',
  download: '<path d="M12 3v12"/><path d="m7 10 5 5 5-5"/><path d="M5 21h14"/>',
  github: '<path d="M9 19c-5 1.5-5-2.5-7-3m14 6v-3.9a3.4 3.4 0 0 0-.9-2.6c3.1-.3 6.4-1.5 6.4-7A5.4 5.4 0 0 0 20 4.8 5 5 0 0 0 19.9 1S18.7.6 16 2.5a13.4 13.4 0 0 0-7 0C6.3.6 5.1 1 5.1 1A5 5 0 0 0 5 4.8a5.4 5.4 0 0 0-1.5 3.8c0 5.4 3.3 6.6 6.4 7A3.4 3.4 0 0 0 9 18.1V22"/>',
  book: '<path d="M4 19.5A2.5 2.5 0 0 1 6.5 17H20V3H6.5A2.5 2.5 0 0 0 4 5.5z"/><path d="M4 19.5V21h16"/>',
  sparkles: '<path d="M12 3l1.9 5.1L19 10l-5.1 1.9L12 17l-1.9-5.1L5 10l5.1-1.9z"/><path d="M19 15l.8 2.2L22 18l-2.2.8L19 21l-.8-2.2L16 18l2.2-.8z"/>',
  search: '<circle cx="11" cy="11" r="7"/><path d="m21 21-4.3-4.3"/>',
  key: '<circle cx="7.5" cy="15.5" r="4.5"/><path d="m10.7 12.3 9.3-9.3M17 6l3 3M14 9l2 2"/>',
  laptop: '<rect x="4" y="4" width="16" height="11" rx="2"/><path d="M2 19h20"/>',
  globe: '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3a14 14 0 0 1 0 18M12 3a14 14 0 0 0 0 18"/>',
  trash: '<path d="M3 6h18M8 6V4h8v2M6 6l1 15h10l1-15"/>',
  lock: '<rect x="4" y="11" width="16" height="10" rx="2"/><path d="M8 11V7a4 4 0 0 1 8 0v4"/>',
  user: '<circle cx="12" cy="8" r="4"/><path d="M4 21a8 8 0 0 1 16 0"/>',
  bolt: '<path d="M13 2 4 14h7l-1 8 9-12h-7z"/>',
  python: '<path d="M12 2c-4 0-4 2-4 2v3h4v1H6S3 8 3 12s3 4 3 4h2v-3s0-2 2-2h5s2 0 2-2V4s0-2-5-2z"/><path d="M12 22c4 0 4-2 4-2v-3h-4v-1h6s3 0 3-4-3-4-3-4h-2v3s0 2-2 2H9s-2 0-2 2v5s0 2 5 2z"/>',
  android: '<path d="M5 10h14v8a2 2 0 0 1-2 2H7a2 2 0 0 1-2-2z"/><path d="M7 10a5 5 0 0 1 10 0M8 4l1.5 2.5M16 4l-1.5 2.5"/>',
};
export const icon = (n: string) => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true">${ICONS[n] || ""}</svg>`;

const NAV = {
  tr: [["features", "Özellikler"], ["download", "İndir"], ["docs", "Belgeler"], ["skills", "Skiller"], ["training", "Model Eğitimi"], ["mobile", "Mobil"]],
  en: [["features", "Features"], ["download", "Download"], ["docs", "Docs"], ["skills", "Skills"], ["training", "Model Training"], ["mobile", "Mobile"]],
};

export interface PageOpts {
  lang: Lang;
  title: string;
  description: string;
  path: string; // canonical path for this language
  altPath: string; // path in the other language
  active?: string;
  body: string;
  jsonld?: object[];
  image?: string;
  noindex?: boolean;
  scripts?: string[];
  siteUrl: string;
}

export function page(o: PageOpts): string {
  const L = o.lang;
  const other: Lang = L === "tr" ? "en" : "tr";
  const site = o.siteUrl;
  const canonical = site + o.path;
  const alt = site + o.altPath;
  const trUrl = L === "tr" ? canonical : alt;
  const enUrl = L === "en" ? canonical : alt;
  const img = site + (o.image || "/img/og.jpg");
  const t = escapeHtml(o.title);
  const d = escapeHtml(o.description);
  const nav = NAV[L].map(([k, label]) => `<a href="${href(k, L)}"${o.active === k ? ' class="active" aria-current="page"' : ""}>${label}</a>`).join("");
  const ld = [
    { "@context": "https://schema.org", "@type": "WebSite", name: "QJarCode", alternateName: ["QJar~Coder", "QJC"], url: site + "/", inLanguage: ["tr", "en"] },
    ...(o.jsonld || []),
  ];
  return `<!doctype html>
<html lang="${L}">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>${t}</title>
<meta name="description" content="${d}">
<link rel="canonical" href="${canonical}">
<link rel="alternate" hreflang="tr" href="${trUrl}">
<link rel="alternate" hreflang="en" href="${enUrl}">
<link rel="alternate" hreflang="x-default" href="${trUrl}">
${o.noindex ? '<meta name="robots" content="noindex, nofollow">' : '<meta name="robots" content="index, follow, max-image-preview:large">'}
<meta name="theme-color" content="#07070A">
<meta name="color-scheme" content="dark">
<meta property="og:type" content="website">
<meta property="og:site_name" content="QJarCode">
<meta property="og:title" content="${t}">
<meta property="og:description" content="${d}">
<meta property="og:url" content="${canonical}">
<meta property="og:image" content="${img}">
<meta property="og:image:width" content="1200">
<meta property="og:image:height" content="630">
<meta property="og:locale" content="${L === "tr" ? "tr_TR" : "en_US"}">
<meta property="og:locale:alternate" content="${L === "tr" ? "en_US" : "tr_TR"}">
<meta name="twitter:card" content="summary_large_image">
<meta name="twitter:title" content="${t}">
<meta name="twitter:description" content="${d}">
<meta name="twitter:image" content="${img}">
<link rel="icon" type="image/png" sizes="64x64" href="/img/fav64.png">
<link rel="apple-touch-icon" href="/img/logo192.png">
<link rel="manifest" href="/manifest.webmanifest">
<link rel="preconnect" href="https://fonts.googleapis.com">
<link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&family=JetBrains+Mono:wght@400;600&family=Space+Grotesk:wght@500;600;700&display=swap">
<link rel="stylesheet" href="/css/site.css?v=3">
<script type="application/ld+json">${JSON.stringify(ld).replace(/</g, "\\u003c")}</script>
</head>
<body data-lang="${L}">
<a class="skip" href="#main">${L === "tr" ? "İçeriğe geç" : "Skip to content"}</a>
<div class="nav-wrap">
<nav class="nav glass" aria-label="${L === "tr" ? "Ana menü" : "Main menu"}">
  <a class="brand" href="${href("home", L)}" aria-label="QJarCode"><img src="/img/logo192.png" alt="" width="34" height="34">QJar~Coder <small>QJC</small></a>
  <button class="menu-btn" aria-label="Menu" aria-expanded="false" data-menu>☰</button>
  <div class="nav-links" data-links>${nav}</div>
  <div class="nav-actions">
    <span class="lang" role="group" aria-label="Language"><a href="${L === "tr" ? o.path : o.altPath}" class="${L === "tr" ? "on" : ""}" hreflang="tr" lang="tr">TR</a><a href="${L === "en" ? o.path : o.altPath}" class="${L === "en" ? "on" : ""}" hreflang="en" lang="en">EN</a></span>
    <a class="btn btn-sm btn-ghost hide-m" href="${href("login", L)}" data-auth-link>${L === "tr" ? "Giriş" : "Sign in"}</a>
    <a class="btn btn-sm btn-primary" href="${href("download", L)}">${L === "tr" ? "İndir" : "Get QJC"}</a>
  </div>
</nav>
</div>
<main id="main">
${o.body}
</main>
${footer(L)}
<script src="/js/site.js?v=3" defer></script>
${(o.scripts || []).map((s) => `<script src="${s}" defer></script>`).join("\n")}
</body>
</html>`;
}

function footer(L: Lang) {
  const tr = L === "tr";
  const y = new Date().getUTCFullYear();
  return `<footer>
<div class="container">
  <div class="foot">
    <div>
      <a class="brand" href="${href("home", L)}"><img src="/img/logo192.png" alt="" width="34" height="34" loading="lazy">QJar~Coder</a>
      <p style="margin-top:14px">${tr ? "Build With QJC — Terminalindeki yapay zekâ yol arkadaşın. Planla, kodla, çalıştır, test et, başar." : "Build With QJC — your AI terminal companion. Plan, code, run, test, succeed."}</p>
    </div>
    <div><h4>${tr ? "Ürün" : "Product"}</h4>
      <a href="${href("features", L)}">${tr ? "Özellikler" : "Features"}</a>
      <a href="${href("download", L)}">${tr ? "İndir" : "Download"}</a>
      <a href="${href("mobile", L)}">${tr ? "Mobil uygulama" : "Mobile app"}</a>
      <a href="${href("training", L)}">${tr ? "Model eğitimi" : "Model training"}</a>
    </div>
    <div><h4>${tr ? "Kaynaklar" : "Resources"}</h4>
      <a href="${href("docs", L)}">${tr ? "Belgeler" : "Docs"}</a>
      <a href="${href("skills", L)}">${tr ? "Skiller" : "Skills"}</a>
      <a href="https://github.com/ThT0AltayHR/qjarcode" rel="noopener">GitHub</a>
      <a href="https://pypi.org/project/qjarcode/" rel="noopener">PyPI</a>
    </div>
    <div><h4>${tr ? "Hesap & Yasal" : "Account & Legal"}</h4>
      <a href="${href("account", L)}">${tr ? "Hesabım" : "My account"}</a>
      <a href="${href("privacy", L)}">${tr ? "Gizlilik" : "Privacy"}</a>
      <a href="${href("terms", L)}">${tr ? "Kullanım koşulları" : "Terms"}</a>
      <a href="${href("license", L)}">${tr ? "Lisans" : "License"}</a>
    </div>
  </div>
  <div class="copyright"><span>© ${y} QJarCode · ${tr ? "Tüm hakları saklıdır." : "All rights reserved."}</span><span>${tr ? "Türkiye'de sevgiyle yapıldı 🧡" : "Made with 🧡 in Türkiye"}</span></div>
</div>
</footer>`;
}

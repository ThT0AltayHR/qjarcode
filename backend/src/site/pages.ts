import { releaseInfo } from "../release";
import { CATEGORY_ORDER, SKILLS, findSkill, meta } from "../skills";
import { Env, escapeHtml as e } from "../util";
import { DOCS, DOC_GROUPS, findDoc } from "./docs";
import { Lang, PAGES, href, icon, page } from "./layout";
import { renderMarkdown } from "./md";

const T = (L: Lang, tr: string, en: string) => (L === "tr" ? tr : en);
const other = (L: Lang): Lang => (L === "tr" ? "en" : "tr");

const MASCOTS: [string, string, string, string, string][] = [
  // file, tr name, en name, tr desc, en desc
  ["idle", "Bekliyor", "Idle", "Komutunu bekliyor", "Waiting for you"],
  ["think", "Düşünüyor", "Think", "Planı kuruyor", "Building the plan"],
  ["write", "Yazıyor", "Write", "Kod yazıyor", "Writing code"],
  ["code", "Kodluyor", "Code", "Kodu önizliyor", "Previewing code"],
  ["run", "Koşuyor", "Run", "Komutu çalıştırıyor", "Running commands"],
  ["error", "Hata!", "Error", "Bir hata buldu", "Found a bug"],
  ["fix", "Düzeltiyor", "Fix", "Hatayı çözüyor", "Fixing it"],
  ["success", "Başardık!", "Success", "Testler geçti", "Tests passed"],
  ["walk", "Yürüyor", "Walk", "Alt ajana gidiyor", "Walking to a subagent"],
  ["carry", "Zamancı", "Zamancı", "Görevi çantasında taşıyor", "Carrying your scheduled task"],
  ["sleep", "Uyuyor", "Sleep", "Terminal kapalı", "Terminal offline"],
  ["wave", "Merhaba", "Hello", "Seni selamlıyor", "Says hello"],
];

function softwareLd(env: Env, L: Lang, version: string) {
  return {
    "@context": "https://schema.org",
    "@type": "SoftwareApplication",
    name: "QJarCode",
    alternateName: "QJar~Coder",
    applicationCategory: "DeveloperApplication",
    operatingSystem: "Linux, macOS, Windows, Android",
    softwareVersion: version,
    description: T(L, "Terminalde çalışan yapay zekâ kodlama ajanı: planlar, kod yazar, çalıştırır, test eder; telefondan kontrol, model eğitimi ve zamanlanmış görevler.", "AI coding agent for your terminal: plans, writes code, runs and tests it; mobile control, model training and scheduled tasks."),
    url: env.SITE_URL + href("home", L),
    downloadUrl: env.PYPI_URL,
    image: env.SITE_URL + "/img/og.jpg",
    offers: { "@type": "Offer", price: "0", priceCurrency: "USD" },
    publisher: { "@type": "Organization", name: "QJarCode", logo: env.SITE_URL + "/img/logo512.png" },
  };
}
const crumbsLd = (env: Env, items: [string, string][]) => ({
  "@context": "https://schema.org",
  "@type": "BreadcrumbList",
  itemListElement: items.map(([name, path], i) => ({ "@type": "ListItem", position: i + 1, name, item: env.SITE_URL + path })),
});

function installBox(cmd = "pip install qjarcode") {
  return `<div class="install glass"><span class="prompt">$</span><code>${e(cmd)}</code><button class="copy" data-copy="${e(cmd)}" type="button">Copy</button></div>`;
}

// ------------------------------------------------------------------ APK download (friendly URL → latest release asset)
export const apkHref = (L: Lang) => (L === "tr" ? "/indir/apk" : "/download/apk");
function fmtSize(bytes: number | null | undefined) {
  if (!bytes || !Number.isFinite(bytes)) return "";
  return (bytes / (1024 * 1024)).toFixed(1).replace(/\.0$/, "") + " MB";
}
function apkMetaChips(L: Lang, rel: any) {
  const size = fmtSize(rel.apk_size);
  return `<div class="apk-meta">
      <span class="apk-chip"><small>${T(L, "Sürüm", "Version")}</small><b data-rel="apk_version">v${e(rel.apk_version)}</b>${rel.apk_version_code ? `<em>(${T(L, "kod", "code")} ${e(String(rel.apk_version_code))})</em>` : ""}</span>
      ${size ? `<span class="apk-chip"><small>${T(L, "Boyut", "Size")}</small><b>${e(size)}</b></span>` : ""}
      <span class="apk-chip"><small>Android</small><b>7.0 – 16</b></span>
    </div>
    ${rel.apk_sha256 ? `<div class="apk-sha"><small>SHA-256</small><code>${e(rel.apk_sha256)}</code><button class="copy" data-copy="${e(rel.apk_sha256)}" type="button">${T(L, "Kopyala", "Copy")}</button></div>` : ""}`;
}
function apkPanel(L: Lang, rel: any) {
  return `<section id="apk" class="apk-section"><div class="container">
  <div class="apk-panel glass glass-hi reveal">
    <div class="apk-main">
      <span class="kicker">${icon("android")}Android APK</span>
      <h2>${T(L, "QJar~Coder'ı telefonuna kur", "Install QJar~Coder on your phone")}</h2>
      <p class="muted">${T(L, "Resmî, imzalı sürüm. Sonraki güncellemeler uygulama içinden otomatik gelir.", "Official signed build. Future updates arrive automatically inside the app.")}</p>
      <a class="btn btn-primary btn-xl" id="apk-download" href="${apkHref(L)}" rel="nofollow">${icon("download")}${T(L, "APK İndir", "Download APK")}</a>
      ${apkMetaChips(L, rel)}
    </div>
    <ol class="apk-steps">
      <li><b>${T(L, "İndir", "Download")}</b><span>${T(L, "“APK İndir”e dokun; QJarCode.apk İndirilenler klasörüne kaydedilir.", "Tap “Download APK”; QJarCode.apk is saved to Downloads.")}</span></li>
      <li><b>${T(L, "Bilinmeyen kaynak izni", "Allow unknown sources")}</b><span>${T(L, "Dosyayı aç. Android sorarsa Ayarlar → “Bu kaynaktan izin ver” (Bilinmeyen uygulamaları yükle) seçeneğini aç. Android 7'de: Ayarlar → Güvenlik → Bilinmeyen kaynaklar.", "Open the file. If Android asks, go to Settings → “Allow from this source” (Install unknown apps). On Android 7: Settings → Security → Unknown sources.")}</span></li>
      <li><b>${T(L, "Yükle ve aç", "Install & open")}</b><span>${T(L, "“Yükle”ye dokun, sonra QJar~Coder'ı aç ve giriş yap. Play Protect uyarısında “Yine de yükle”yi seç.", "Tap “Install”, then open QJar~Coder and sign in. If Play Protect warns, choose “Install anyway”.")}</span></li>
    </ol>
  </div>
</div></section>`;
}

// ------------------------------------------------------------------ HOME
export async function homePage(env: Env, L: Lang) {
  const rel = await releaseInfo(env);
  const feats: [string, string, string, string, string, boolean?][] = [
    ["terminal", "Terminal TUI ajanı", "Terminal TUI agent", "Komut paleti, canlı maskotlar, temalar ve izin modlarıyla zengin bir terminal arayüzü.", "A rich terminal UI with a command palette, live mascots, themes and permission modes."],
    ["cpu", "Sıfırdan model eğitimi", "Train models from scratch", "Kendi verinle llama mimarisinde model eğit, GGUF olarak dışa aktar ve hemen test et.", "Train a llama-architecture model on your data, export to GGUF and test it right away.", true],
    ["phone", "Mobil bulut kontrol", "Mobile cloud control", "Sohbetleri telefondan canlı izle, izinleri onayla, dosyaları indir, görev gönder.", "Follow chats live from your phone, approve permissions, download files, send tasks."],
    ["puzzle", "Skiller", "Skills", "BrainKit 3.7 yerleşik; git'ten skill ekle, yapay zekâya yeni skill yazdır.", "BrainKit 3.7 built in; add skills from git or let the AI author new ones.", true],
    ["users", "Alt ajanlar", "Subagents", "Büyük işleri paralel alt ajanlara böl; her biri kendi bağlamıyla çalışır.", "Split big jobs across parallel subagents, each with its own context."],
    ["clock", "Zamancı", "Zamancı scheduler", "“Yarın 12:00'de şunu yap” — zamanlanmış ve tekrarlanan görevler.", "“Do this tomorrow at 12:00” — scheduled and recurring tasks.", true],
    ["qr", "QR ile giriş", "QR login", "Terminalde şifre yazmadan, telefonla tek dokunuşta giriş.", "Sign in on the terminal with one tap on your phone — no password typing."],
    ["shield", "2FA & güvenlik", "2FA & security", "Google Authenticator uyumlu iki adımlı doğrulama, hash'li oturumlar.", "Google Authenticator compatible 2FA, hashed sessions.", true],
  ];
  const rows: [string, string, string, string, string, string[], string[], string][] = [
    ["terminal", "Terminalin artık bir ekibi var", "Your terminal now has a team", "QJC planlar, dosyaları okur, düzenlemeleri önerir, testleri çalıştırır ve kanıtla raporlar. Ekrandaki maskotlar ne yaptığını canlı gösterir.", "QJC plans, reads files, proposes edits, runs tests and reports with evidence. The on-screen mascots show what it's doing, live.",
      ["/ ile açılan komut paleti", "gece · gündüz · amber · violet temaları", "ask · auto-edit · full-auto izin modları", "Linux, macOS, Windows, Termux"],
      ["Command palette with /", "night · day · amber · violet themes", "ask · auto-edit · full-auto permission modes", "Linux, macOS, Windows, Termux"], "features"],
    ["training", "Kendi modelini sıfırdan eğit", "Train your own model from scratch", "Donanımını algılar (CPU, RAM, CUDA/MPS/ROCm), tokenizer kurar, llama mimarisinde bir model eğitir ve GGUF olarak ana klasörüne kaydeder.", "Detects your hardware (CPU, RAM, CUDA/MPS/ROCm), builds a tokenizer, trains a llama-architecture model and saves a GGUF to your home folder.",
      ["Byte-level BPE tokenizer", "Checkpoint & devam ettirme", "GGUF F16 / Q8_0 dışa aktarım", "/test-model ile anında test"],
      ["Byte-level BPE tokenizer", "Checkpoints & resume", "GGUF F16 / Q8_0 export", "Instant test with /test-model"], "training"],
    ["mobile", "Telefonun, terminalinin kumandası", "Your phone is the remote", "Terminal ID ve PIN ile eşleştir. Sohbetleri canlı izle, izin kartlarını onayla, kod önizlemelerini oku, dosyaları İndirilenler'e kaydet.", "Pair with your Terminal ID and PIN. Follow chats live, approve permission cards, read code previews, save files to Downloads.",
      ["macOS tarzı cam dock", "Canlı olay akışı", "Android 7 – 16 desteği", "Kişisel yapay zekâ bildirimleri"],
      ["macOS-style glass dock", "Live event stream", "Android 7 – 16 support", "Personal AI notifications"], "mobile"],
    ["agents", "Skiller ve alt ajanlarla ölçeklen", "Scale with skills and subagents", "151 yerleşik BrainKit skili: komutlar, iş akışları, uzmanlık modülleri. Alt ajanlar işi paylaşır ve standart devir şemasıyla rapor verir.", "151 built-in BrainKit skills: commands, workflows, specialist modules. Subagents share the work and report with a standard handoff schema.",
      ["/skill add <git-url>", "Claude Code & Codex skill uyumu", "Yeniden başlatmadan yükleme", "Paralel /agents"],
      ["/skill add <git-url>", "Claude Code & Codex skill compatible", "Hot-load without restart", "Parallel /agents"], "skills"],
    ["zamanci", "Zamancı görevini unutmaz", "Zamancı never forgets", "Görevi okur, çantasına koyar ve zamanı gelince terminaline taşır. Günlük ve haftalık tekrar, saat dilimi desteği.", "It reads your task, packs it in its bag and carries it to your terminal when it's due. Daily and weekly repeats, timezone aware.",
      ["Terminal veya telefondan zamanla", "Günlük / haftalık tekrar", "Sonuç telefona bildirim olarak", "Europe/Istanbul varsayılan"],
      ["Schedule from terminal or phone", "Daily / weekly repeats", "Result as a phone notification", "Europe/Istanbul by default"], "docs"],
    ["security", "Güvenlik, varsayılan olarak", "Secure by default", "QR ile şifresiz giriş, Google Authenticator ile 2FA, hash'lenmiş oturumlar. Yapay zekâ anahtarları asla cihazına inmez.", "Password-less QR login, 2FA with Google Authenticator, hashed sessions. AI keys never touch your device.",
      ["PBKDF2-SHA256, 100k tur", "TOTP (RFC 6238)", "Cihaz yönetimi ve oturum iptali", "Tek tıkla hesap silme"],
      ["PBKDF2-SHA256, 100k iterations", "TOTP (RFC 6238)", "Device management & revocation", "One-click account deletion"], "account"],
  ];
  const body = `
<section class="hero">
  <div class="container hero-grid">
    <div>
      <span class="eyebrow"><b>v${e(rel.cli_version)}</b> ${T(L, "Plan · Kod · Çalıştır · Test · Başarı", "Plan · Code · Run · Tests · Success")}</span>
      <h1>${T(L, 'Terminalindeki <span class="grad">yapay zekâ ekibin</span>.', 'Your <span class="grad">AI team</span> in the terminal.')}</h1>
      <p class="lead">${T(L, "QJar~Coder planlar, kod yazar, çalıştırır ve test eder. Telefonundan yönet, kendi modelini eğit, görevleri zamanla — sevimli turuncu ajanlar her adımı sana gösterir.", "QJar~Coder plans, writes, runs and tests your code. Control it from your phone, train your own model, schedule tasks — cute orange agents show you every step.")}</p>
      <div class="cta-row">
        <a class="btn btn-primary" href="${href("download", L)}">${icon("download")}${T(L, "Ücretsiz indir", "Download free")}</a>
        <a class="btn btn-ghost btn-apk" href="${apkHref(L)}" rel="nofollow">${icon("android")}${T(L, "APK İndir", "Download APK")} <span class="ver">v${e(rel.apk_version)}${rel.apk_size ? " · " + e(fmtSize(rel.apk_size)) : ""}</span></a>
        <a class="btn btn-ghost" href="${href("docs", L)}">${icon("book")}${T(L, "Belgeleri oku", "Read the docs")}</a>
      </div>
      ${installBox()}
      <div class="trust"><span>${icon("bolt")}Gemini flash-lite</span><span>${icon("android")}Android 7–16</span><span>${icon("python")}Python 3.9+</span><span>${icon("shield")}2FA</span></div>
    </div>
    <div class="hero-art">
      <div class="hero-frame glass glass-hi"><img src="/img/hero.webp" alt="${T(L, "QJC maskotları cam panellerle kod yazıyor", "QJC mascots coding among glass panels")}" width="1376" height="768" fetchpriority="high"></div>
      <div class="chip glass c1"><span class="dot"></span><div>${T(L, "Testler geçti", "Tests passed")}<small>42 / 42 ✓</small></div></div>
      <div class="chip glass c2"><img src="/img/m/think.webp" alt="" width="36" height="36"><div>${T(L, "Plan hazırlanıyor…", "Planning…")}<small>${T(L, "3 adım · 2 dosya", "3 steps · 2 files")}</small></div></div>
      <div class="chip glass c3"><img src="/img/m/carry.webp" alt="" width="36" height="36"><div>Zamancı<small>${T(L, "Yarın 12:00", "Tomorrow 12:00")}</small></div></div>
    </div>
  </div>
  <div class="container">
    <div class="flow">
      ${[["think", "Plan", T(L, "Hedefi anlar", "Understands the goal")], ["write", T(L, "Kod", "Code"), T(L, "Değişiklikleri yazar", "Writes the changes")], ["run", T(L, "Çalıştır", "Run"), T(L, "Komutları çalıştırır", "Runs commands")], ["fix", "Test", T(L, "Hataları düzeltir", "Fixes failures")], ["success", T(L, "Başarı", "Success"), T(L, "Kanıtla raporlar", "Reports with evidence")]]
        .map(([m, b, s]) => `<div class="flow-step glass"><img src="/img/m/${m}.webp" alt="" width="84" height="84" loading="lazy"><b>${b}</b><span>${s}</span></div>`).join("")}
    </div>
  </div>
</section>

<section id="features">
  <div class="container">
    <div class="section-head reveal"><span class="kicker">${T(L, "Özellikler", "Features")}</span><h2>${T(L, "Bir kodlama ajanından beklediğin her şey — ve fazlası", "Everything you want from a coding agent — and more")}</h2><p>${T(L, "Terminal, telefon ve kendi modelin tek bir hesapta buluşuyor.", "Terminal, phone and your own models meet in one account.")}</p></div>
    <div class="cards">
      ${feats.map(([ic, tr, en, dtr, den, v]) => `<article class="card glass reveal"><div class="ico${v ? " v" : ""}">${icon(ic)}</div><h3>${T(L, tr, en)}</h3><p>${T(L, dtr, den)}</p></article>`).join("")}
    </div>
  </div>
</section>

<section>
  <div class="container">
    ${rows.map(([img, htr, hen, ptr, pen, ttr, ten, link], i) => `
    <div class="show${i % 2 ? " rev" : ""} reveal">
      <div class="show-img glass glass-hi"><img src="/img/${img}.webp" alt="${e(T(L, htr, hen))}" width="1200" height="900" loading="lazy"></div>
      <div>
        <span class="kicker">0${i + 1}</span>
        <h2>${T(L, htr, hen)}</h2>
        <p>${T(L, ptr, pen)}</p>
        <ul class="ticks">${(L === "tr" ? ttr : ten).map((x) => `<li>${e(x)}</li>`).join("")}</ul>
        <p style="margin-top:22px"><a class="btn btn-ghost btn-sm" href="${href(link, L)}">${T(L, "Daha fazla", "Learn more")} →</a></p>
      </div>
    </div>`).join("")}
  </div>
</section>

<section id="mascots">
  <div class="container">
    <div class="section-head reveal"><span class="kicker">${T(L, "Maskotlar", "Mascots")}</span><h2>${T(L, "Ajanların ne yaptığını <span class=\"grad\">görürsün</span>", "You <span class=\"grad\">see</span> what your agents do")}</h2><p>${T(L, "Her durumun bir hali var: düşünmek, yazmak, hata bulmak, düzeltmek, kutlamak. Terminalde, uygulamada ve burada aynı ekip.", "Every state has a pose: thinking, writing, finding bugs, fixing, celebrating. Same team in the terminal, the app and here.")}</p></div>
    <div class="gallery">
      ${MASCOTS.map(([f, ntr, nen, dtr, den]) => `<figure class="mascot glass" style="margin:0"><img src="/img/m/${f}.webp" alt="${e(T(L, ntr, nen))}" width="320" height="320" loading="lazy"><b>${T(L, ntr, nen)}</b><span>${T(L, dtr, den)}</span></figure>`).join("")}
    </div>
    <div class="lane glass" aria-hidden="true">
      <div class="walker"><span class="bubble">${T(L, "Hata buldum, çözüyorum!", "Found a bug, fixing it!")}</span><img src="/img/m/walk.webp" alt=""></div>
      <div class="walker w2"><span class="bubble">${T(L, "Görevi taşıyorum…", "Carrying your task…")}</span><img src="/img/m/carry.webp" alt=""></div>
      <div class="walker w3"><span class="bubble">${T(L, "Başardık!", "We did it!")}</span><img src="/img/m/run.webp" alt=""></div>
    </div>
  </div>
</section>

${downloadSection(L, rel)}

<section>
  <div class="container">
    <div class="section-head reveal"><span class="kicker">SSS</span><h2>${T(L, "Merak edilenler", "Questions")}</h2></div>
    <div class="faq">
      ${[
        [T(L, "QJarCode ücretsiz mi?", "Is QJarCode free?"), T(L, "Evet. Kurulum ve kullanım ücretsizdir. Yazılım kapalı kaynaklıdır ve QJarCode Proprietary License ile dağıtılır.", "Yes. Installing and using it is free. The software is closed-source and distributed under the QJarCode Proprietary License.")],
        [T(L, "Hangi yapay zekâ modelini kullanıyor?", "Which AI model does it use?"), T(L, "Google Gemini'nin hızlı flash-lite ailesinin en güncel ücretsiz modeli. Model kaldırılırsa sunucu otomatik olarak en yenisine geçer.", "The newest free model of Google Gemini's fast flash-lite family. If a model is retired, the server automatically switches to the newest one.")],
        [T(L, "Telefonum olmadan kullanabilir miyim?", "Can I use it without a phone?"), T(L, "Elbette. Mobil uygulama isteğe bağlıdır; terminal tek başına tam bir ajandır.", "Of course. The mobile app is optional; the terminal is a full agent on its own.")],
        [T(L, "Eğittiğim model nereye kaydediliyor?", "Where is my trained model saved?"), T(L, "Ana klasörüne: ~/model-adi.gguf. llama.cpp, LM Studio veya Ollama ile kullanabilirsin.", "To your home folder: ~/model-name.gguf. Use it with llama.cpp, LM Studio or Ollama.")],
      ].map(([q, a]) => `<details class="glass"><summary>${q}</summary><p>${a}</p></details>`).join("")}
    </div>
  </div>
</section>

<section>
  <div class="container">
    <div class="cta glass glass-hi reveal">
      <div><h2>${T(L, "Build With QJC.", "Build With QJC.")}</h2><p class="muted">${T(L, "Tek komutla kur, dakikalar içinde ilk görevini bitir.", "Install with one command and finish your first task in minutes.")}</p>
      <div class="cta-row" style="margin-bottom:0"><a class="btn btn-primary" href="${href("signup", L)}">${T(L, "Hesap oluştur", "Create account")}</a><a class="btn btn-ghost" href="${href("features", L)}">${T(L, "Tüm özellikler", "All features")}</a></div></div>
      <img src="/img/m/wave.webp" alt="" width="240" height="240" loading="lazy">
    </div>
  </div>
</section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "QJarCode — Terminalindeki yapay zekâ kodlama ajanı | QJC", "QJarCode — AI coding agent for your terminal | QJC"), description: T(L, "QJar~Coder (QJC): planlayan, kod yazan, çalıştıran ve test eden terminal yapay zekâ ajanı. Mobil kontrol, sıfırdan model eğitimi (GGUF), skiller, alt ajanlar, zamanlanmış görevler, QR giriş ve 2FA.", "QJar~Coder (QJC): a terminal AI agent that plans, writes, runs and tests code. Mobile control, model training from scratch (GGUF), skills, subagents, scheduled tasks, QR login and 2FA."), path: href("home", L), altPath: href("home", other(L)), active: "home", body, jsonld: [softwareLd(env, L, rel.cli_version)] });
}

function downloadSection(L: Lang, rel: any) {
  return `<section id="download">
  <div class="container">
    <div class="section-head reveal"><span class="kicker">${T(L, "İndir", "Download")}</span><h2>${T(L, "Her yerde QJC", "QJC everywhere")}</h2><p>${T(L, "Terminal için pip, telefon için APK. Aynı hesap, senkron sohbetler.", "pip for the terminal, APK for your phone. One account, synced chats.")}</p></div>
    <div class="dl-grid">
      <div class="dl glass glass-hi reveal">
        <h3>${icon("terminal")}${T(L, "Terminal (CLI)", "Terminal (CLI)")} <span class="ver" data-rel="cli_version">v${e(rel.cli_version)}</span></h3>
        <p>${T(L, "Linux, macOS, Windows ve Android Termux. Python 3.9+.", "Linux, macOS, Windows and Android Termux. Python 3.9+.")}</p>
        ${installBox()}
        <a class="btn btn-ghost" href="${e(rel.pypi_url)}" rel="noopener">${icon("python")}PyPI</a>
      </div>
      <div class="dl glass glass-hi reveal">
        <h3>${icon("android")}Android <span class="ver" data-rel="apk_version">v${e(rel.apk_version)}</span></h3>
        <p>${T(L, "Android 7.0'dan 16'ya kadar. Canlı sohbetler, izin kartları, dosya indirme, görevler.", "Android 7.0 through 16. Live chats, permission cards, file downloads, tasks.")}</p>
        ${apkMetaChips(L, rel)}
        <a class="btn btn-primary" href="${apkHref(L)}" rel="nofollow">${icon("download")}${T(L, "APK İndir", "Download APK")}</a>
      </div>
      <div class="dl glass glass-hi reveal">
        <h3>${icon("github")}GitHub</h3>
        <p>${T(L, "Sürümler, değişiklik notları ve beyin arşivleri (brain-3.7).", "Releases, changelogs and brain archives (brain-3.7).")}</p>
        <a class="btn btn-ghost" href="${e(rel.github_url)}" rel="noopener">${icon("github")}${T(L, "Depoyu aç", "Open repository")}</a>
      </div>
    </div>
  </div>
</section>`;
}

// ------------------------------------------------------------------ FEATURES
export async function featuresPage(env: Env, L: Lang) {
  const groups: [string, string, string, [string, string, string, string][]][] = [
    ["terminal", T(L, "Terminal ajanı", "Terminal agent"), T(L, "Textual + Rich ile yapılmış modern bir TUI.", "A modern TUI built with Textual + Rich."), [
      ["Komut paleti", "Command palette", "/ yazınca açılan, aranabilir komut listesi.", "Searchable command list that opens with /."],
      ["Araç döngüsü", "Tool loop", "Dosya okuma/yazma, arama, komut ve Python çalıştırma, web, git.", "Read/write files, search, run commands and Python, web, git."],
      ["İzin modları", "Permission modes", "ask, auto-edit, full-auto — telefona yansıyan izin kartları.", "ask, auto-edit, full-auto — permission cards mirrored to the phone."],
      ["Temalar", "Themes", "gece, gündüz, amber, violet.", "night, day, amber, violet."]]],
    ["cpu", T(L, "Model eğitimi", "Model training"), T(L, "Kendi küçük dil modelini kendi bilgisayarında eğit.", "Train your own small language model on your own machine."), [
      ["Donanım algılama", "Hardware detection", "CPU çekirdekleri, RAM, CUDA / MPS / ROCm.", "CPU cores, RAM, CUDA / MPS / ROCm."],
      ["Sıfırdan llama", "llama from scratch", "Byte-level BPE tokenizer + decoder, boyut donanıma göre.", "Byte-level BPE tokenizer + decoder sized to your hardware."],
      ["GGUF dışa aktarım", "GGUF export", "F16 veya Q8_0, ~/model.gguf konumuna.", "F16 or Q8_0, to ~/model.gguf."],
      ["Yükle & paylaş", "Upload & share", "catbox, litterbox, gofile, pixeldrain yedekleriyle; telefona dosya kartı.", "catbox, litterbox, gofile, pixeldrain fallbacks; file card to your phone."]]],
    ["phone", T(L, "Mobil uygulama", "Mobile app"), T(L, "Flutter ile yapılmış, Android 7–16.", "Built with Flutter, Android 7–16."), [
      ["Cam dock", "Glass dock", "Sohbetler, Görevler, Dosyalar, Bildirimler, Profil.", "Chats, Tasks, Files, Notifications, Profile."],
      ["Canlı sohbet", "Live chat", "Terminal sohbetlerini anlık izle ve mesaj gönder.", "Follow terminal chats in real time and send messages."],
      ["Dosya kartları", "File cards", "Tek dokunuşla İndirilenler klasörüne.", "One tap to your Downloads folder."],
      ["QR onay", "QR approve", "Terminal girişlerini telefondan onayla.", "Approve terminal sign-ins from your phone."]]],
    ["puzzle", T(L, "Skiller & alt ajanlar", "Skills & subagents"), T(L, "Yetenekleri genişlet, işi paylaştır.", "Extend capabilities, share the work."), [
      ["BrainKit 3.7", "BrainKit 3.7", "151 yerleşik skill: komutlar, iş akışları, modüller.", "151 built-in skills: commands, workflows, modules."],
      ["Git'ten skill", "Skills from git", "Claude Code / Codex skill depolarını ekle.", "Add Claude Code / Codex skill repos."],
      ["Alt ajanlar", "Subagents", "Paralel işçiler, standart devir şeması.", "Parallel workers, standard handoff schema."],
      ["Hafıza", "Memory", "Yapay zekânın hatırlamasını istediklerin.", "Things you want the AI to remember."]]],
    ["clock", T(L, "Zamancı & bildirimler", "Zamancı & notifications"), T(L, "Görevler zamanında, bildirimler kişisel.", "Tasks on time, notifications personal."), [
      ["Zamanlanmış görevler", "Scheduled tasks", "Tek seferlik, günlük, haftalık.", "One-off, daily, weekly."],
      ["Kişisel bildirimler", "Personal notifications", "“Ali, dünkü model eğitimine devam edelim mi?”", "“Ali, shall we continue yesterday’s training?”"],
      ["Saat dilimi", "Timezones", "Her görev kendi saat dilimiyle.", "Every task keeps its timezone."],
      ["Teslim garantisi", "Delivery", "Terminal açılınca bekleyen görevler teslim edilir.", "Pending tasks are delivered when the terminal comes online."]]],
    ["shield", T(L, "Güvenlik", "Security"), T(L, "Hesabın ve kodun güvende.", "Your account and code stay safe."), [
      ["QR giriş", "QR login", "Terminalde şifre yazmadan giriş.", "Sign in without typing a password in the terminal."],
      ["2FA", "2FA", "Google Authenticator uyumlu TOTP.", "Google Authenticator compatible TOTP."],
      ["Cihaz yönetimi", "Device management", "Oturumları gör ve iptal et.", "See and revoke sessions."],
      ["Sunucu taraflı anahtarlar", "Server-side keys", "Yapay zekâ anahtarları asla istemciye inmez.", "AI keys never reach the client."]]],
  ];
  const body = `
<section class="page-hero"><div class="container">
  <img class="mascot-top" src="/img/m/success.webp" alt="" width="120" height="120">
  <h1>${T(L, 'Tüm <span class="grad">özellikler</span>', 'All <span class="grad">features</span>')}</h1>
  <p>${T(L, "Terminalde güçlü bir ajan, cebinde bir kumanda, bilgisayarında kendi modelin.", "A powerful agent in your terminal, a remote in your pocket, your own model on your machine.")}</p>
</div></section>
<section style="padding-top:20px"><div class="container">
${groups.map(([ic, h, p, items], gi) => `
  <div class="show${gi % 2 ? " rev" : ""} reveal" style="margin-bottom:70px">
    <div class="show-img glass glass-hi"><img src="/img/${["terminal", "training", "mobile", "agents", "zamanci", "security"][gi]}.webp" alt="${e(h)}" width="1200" height="900" loading="lazy"></div>
    <div><span class="kicker">${icon(ic).replace("<svg", '<svg style="width:16px;vertical-align:-3px;margin-right:6px"')}${e(h)}</span><h2>${e(p)}</h2>
      <div class="cards" style="grid-template-columns:1fr 1fr;margin-top:18px">${items.map(([a, b, c, d]) => `<div class="card glass" style="padding:18px"><h3 style="font-size:1.02rem">${T(L, a, b)}</h3><p>${T(L, c, d)}</p></div>`).join("")}</div>
    </div>
  </div>`).join("")}
</div></section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Özellikler — QJarCode", "Features — QJarCode"), description: T(L, "QJarCode özellikleri: terminal TUI ajanı, sıfırdan GGUF model eğitimi, mobil bulut kontrol, skiller, alt ajanlar, Zamancı zamanlanmış görevler, QR giriş ve 2FA.", "QJarCode features: terminal TUI agent, GGUF model training from scratch, mobile cloud control, skills, subagents, Zamancı scheduled tasks, QR login and 2FA."), path: href("features", L), altPath: href("features", other(L)), active: "features", body, jsonld: [crumbsLd(env, [["QJarCode", href("home", L)], [T(L, "Özellikler", "Features"), href("features", L)]])] });
}

// ------------------------------------------------------------------ DOWNLOAD
export async function downloadPage(env: Env, L: Lang) {
  const rel = await releaseInfo(env);
  const body = `
<section class="page-hero"><div class="container">
  <img class="mascot-top" src="/img/m/carry.webp" alt="" width="120" height="120">
  <h1>${T(L, 'QJC\'yi <span class="grad">indir</span>', 'Get <span class="grad">QJC</span>')}</h1>
  <p>${T(L, "Ücretsiz. Tek komut. Terminal ve telefon için.", "Free. One command. For terminal and phone.")}</p>
  <div class="cta-row" style="justify-content:center"><a class="btn btn-primary btn-xl" href="${apkHref(L)}" rel="nofollow">${icon("download")}${T(L, "APK İndir", "Download APK")} <span class="ver ver-dark">v${e(rel.apk_version)}${rel.apk_size ? " · " + e(fmtSize(rel.apk_size)) : ""}</span></a><a class="btn btn-ghost" href="#apk">${T(L, "Kurulum adımları", "Install steps")}</a></div>
</div></section>
${apkPanel(L, rel)}
${downloadSection(L, rel)}
<section style="padding-top:0"><div class="container">
  <div class="split">
    <div class="glass panel"><h2>${icon("terminal")}${T(L, "Terminal kurulumu", "Terminal setup")}</h2>
      <div class="steps">
        <div class="step glass"><h3>${T(L, "Kur", "Install")}</h3><pre>pip install -U qjarcode</pre></div>
        <div class="step glass"><h3>${T(L, "Başlat", "Launch")}</h3><pre>qjc</pre></div>
        <div class="step glass"><h3>${T(L, "Giriş yap", "Sign in")}</h3><p>${T(L, "Giriş yap, kayıt ol ya da QR ile telefondan onayla.", "Sign in, sign up or approve a QR code from your phone.")}</p></div>
      </div></div>
    <div class="glass panel"><h2>${icon("android")}${T(L, "Android kurulumu", "Android setup")}</h2>
      <div class="steps">
        <div class="step glass"><h3>${T(L, "APK'yı indir", "Download the APK")}</h3><p>${T(L, "Yukarıdaki “APK İndir” düğmesiyle en son sürümü indir.", "Download the latest build with the “Download APK” button above.")}</p></div>
        <div class="step glass"><h3>${T(L, "Yüklemeye izin ver", "Allow install")}</h3><p>${T(L, "Android sorarsa “Bilinmeyen uygulamaları yükle” iznini ver. Uygulama sonraki güncellemeleri kendisi indirir.", "If Android asks, allow “Install unknown apps”. The app downloads future updates itself.")}</p></div>
        <div class="step glass"><h3>${T(L, "Terminali eşleştir", "Pair your terminal")}</h3><p>${T(L, "Profil → Terminal eşleştir: Terminal ID + PIN.", "Profile → Pair terminal: Terminal ID + PIN.")}</p></div>
      </div></div>
  </div>
</div></section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "İndir — QJarCode CLI ve Android APK", "Download — QJarCode CLI and Android APK"), description: T(L, "QJarCode'u indir: pip install qjarcode ile terminal ajanı, Android 7–16 için APK. Ücretsiz.", "Download QJarCode: the terminal agent via pip install qjarcode and the APK for Android 7–16. Free."), path: href("download", L), altPath: href("download", other(L)), active: "download", body, jsonld: [softwareLd(env, L, rel.cli_version)] });
}

// ------------------------------------------------------------------ DOCS
function docsSide(L: Lang, activeSlug?: string) {
  const groups = (["start", "use", "ref"] as const).map((g) => `<h4>${DOC_GROUPS[g][L]}</h4>${DOCS.filter((d) => d.group === g).map((d) => `<a href="${href("docs", L)}/${d[L].slug}"${d[L].slug === activeSlug ? ' class="active" aria-current="page"' : ""}>${e(d[L].title)}</a>`).join("")}`).join("");
  return `<aside class="side glass">${groups}<h4>${T(L, "Rehberler", "Guides")}</h4><a href="${href("training", L)}">${T(L, "Model eğitimi", "Model training")}</a><a href="${href("mobile", L)}">${T(L, "Mobil uygulama", "Mobile app")}</a><a href="${href("skills", L)}">${T(L, "Skill kataloğu", "Skill catalog")}</a></aside>`;
}
export function docsIndex(env: Env, L: Lang) {
  const body = `
<section class="page-hero"><div class="container">
  <img class="mascot-top" src="/img/m/think.webp" alt="" width="120" height="120">
  <h1>${T(L, "Belgeler", "Documentation")}</h1>
  <p>${T(L, "Kurulumdan API'ye kadar QJarCode hakkında bilmen gereken her şey.", "Everything about QJarCode, from installation to the API.")}</p>
</div></section>
<div class="container docs">
  ${docsSide(L)}
  <div>
    <div class="skill-grid" style="grid-template-columns:repeat(2,1fr)">
      ${DOCS.map((d) => `<a class="skill glass" href="${href("docs", L)}/${d[L].slug}"><span class="cat">${DOC_GROUPS[d.group][L]}</span><b>${e(d[L].title)}</b><p>${e(d[L].desc)}</p></a>`).join("")}
    </div>
  </div>
</div>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Belgeler — QJarCode", "Documentation — QJarCode"), description: T(L, "QJarCode belgeleri: hızlı başlangıç, kurulum, komutlar, mobil eşleştirme, zamanlanmış görevler, skiller, güvenlik ve API referansı.", "QJarCode docs: getting started, installation, commands, mobile pairing, scheduled tasks, skills, security and API reference."), path: href("docs", L), altPath: href("docs", other(L)), active: "docs", body });
}
export function docPage(env: Env, L: Lang, slug: string) {
  const d = findDoc(L, slug);
  if (!d) return null;
  const idx = DOCS.indexOf(d);
  const prev = DOCS[idx - 1], next = DOCS[idx + 1];
  const body = `
<div class="container docs">
  ${docsSide(L, slug)}
  <article class="prose glass">
    <div class="crumbs"><a href="${href("docs", L)}">${T(L, "Belgeler", "Docs")}</a> / ${e(d[L].title)}</div>
    ${renderMarkdown(d[L].md)}
    <div class="pager">${prev ? `<a class="btn btn-ghost btn-sm" href="${href("docs", L)}/${prev[L].slug}">← ${e(prev[L].title)}</a>` : "<span></span>"}${next ? `<a class="btn btn-ghost btn-sm" href="${href("docs", L)}/${next[L].slug}">${e(next[L].title)} →</a>` : ""}</div>
  </article>
</div>`;
  const o = other(L);
  return page({ lang: L, siteUrl: env.SITE_URL, title: `${d[L].title} — ${T(L, "QJarCode Belgeleri", "QJarCode Docs")}`, description: d[L].desc, path: `${href("docs", L)}/${slug}`, altPath: `${href("docs", o)}/${d[o].slug}`, active: "docs", body, jsonld: [{ "@context": "https://schema.org", "@type": "TechArticle", headline: d[L].title, description: d[L].desc, inLanguage: L, url: env.SITE_URL + `${href("docs", L)}/${slug}` }, crumbsLd(env, [["QJarCode", href("home", L)], [T(L, "Belgeler", "Docs"), href("docs", L)], [d[L].title, `${href("docs", L)}/${slug}`]])] });
}

// ------------------------------------------------------------------ SKILLS
export function skillsIndex(env: Env, L: Lang) {
  const cats = CATEGORY_ORDER.filter((c) => SKILLS.some((s) => s.category === c));
  const catLabel = (c: string) => { const s = SKILLS.find((x) => x.category === c)!; return L === "tr" ? s.category_tr : s.category_en; };
  const body = `
<section class="page-hero"><div class="container">
  <img class="mascot-top" src="/img/m/code.webp" alt="" width="120" height="120">
  <h1>${T(L, 'Skill <span class="grad">kataloğu</span>', 'Skill <span class="grad">catalog</span>')}</h1>
  <p>${T(L, `BrainKit ${SKILLS[0]?.version || "3.7"} ile gelen ${SKILLS.length} yerleşik skill. QJC bunları otomatik kullanır; terminalde /skills ile de görebilirsin.`, `${SKILLS.length} built-in skills from BrainKit ${SKILLS[0]?.version || "3.7"}. QJC uses them automatically; see them in the terminal with /skills.`)}</p>
</div></section>
<div class="container" style="padding-bottom:80px">
  <div class="skill-tools glass">
    <label class="search">${icon("search")}<span class="sr-only">${T(L, "Ara", "Search")}</span><input type="search" placeholder="${T(L, "Skill ara… (ör. debug, cloudflare, test)", "Search skills… (e.g. debug, cloudflare, test)")}" data-skill-search></label>
    <div class="chips" data-chips><button class="on" data-cat="">${T(L, "Tümü", "All")} (${SKILLS.length})</button>${cats.map((c) => `<button data-cat="${c}">${e(catLabel(c))} (${SKILLS.filter((s) => s.category === c).length})</button>`).join("")}</div>
  </div>
  <div class="skill-grid" data-skill-grid>
    ${SKILLS.map((s) => `<a class="skill glass" href="${href("skills", L)}/${s.slug}" data-cat="${s.category}" data-text="${e((s.title + " " + s.slug + " " + s.summary).toLowerCase())}"><span class="cat">${e(L === "tr" ? s.category_tr : s.category_en)}</span><b>${e(s.title)}</b><p>${e(s.summary)}</p><code>${e(s.slug)}</code></a>`).join("")}
  </div>
  <p class="center muted hidden" data-skill-empty>${T(L, "Eşleşen skill yok.", "No matching skills.")}</p>
</div>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Skiller — QJarCode BrainKit skill kataloğu", "Skills — QJarCode BrainKit skill catalog"), description: T(L, `QJarCode'un ${SKILLS.length} yerleşik BrainKit skilli: komutlar, iş akışları, uzmanlık modülleri, politikalar ve şablonlar.`, `QJarCode's ${SKILLS.length} built-in BrainKit skills: commands, workflows, specialist modules, policies and templates.`), path: href("skills", L), altPath: href("skills", other(L)), active: "skills", body, jsonld: [{ "@context": "https://schema.org", "@type": "ItemList", numberOfItems: SKILLS.length, itemListElement: SKILLS.slice(0, 50).map((s, i) => ({ "@type": "ListItem", position: i + 1, url: env.SITE_URL + `${href("skills", L)}/${s.slug}`, name: s.title })) }] });
}
export function skillPage(env: Env, L: Lang, slug: string) {
  const s = findSkill(slug);
  if (!s || s.slug !== slug) return null;
  const related = SKILLS.filter((x) => x.category === s.category && x.slug !== s.slug).slice(0, 8);
  const body = `
<div class="container docs">
  <aside class="side glass"><h4>${e(L === "tr" ? s.category_tr : s.category_en)}</h4>${related.map((r) => `<a href="${href("skills", L)}/${r.slug}">${e(r.title)}</a>`).join("")}<h4>${T(L, "Katalog", "Catalog")}</h4><a href="${href("skills", L)}">← ${T(L, "Tüm skiller", "All skills")}</a></aside>
  <article class="prose glass">
    <div class="crumbs"><a href="${href("skills", L)}">${T(L, "Skiller", "Skills")}</a> / ${e(s.title)}</div>
    <h1>${e(s.title)}</h1>
    <div class="skill-meta"><span class="pill o">${e(L === "tr" ? s.category_tr : s.category_en)}</span><span class="pill">v${e(s.version)}</span><span class="pill">${e(s.source)}</span><span class="pill"><code style="background:none;border:0;padding:0">${e(s.path)}</code></span></div>
    <blockquote>${T(L, "Terminalde kullan:", "Use in the terminal:")} <code>/skills ${e(s.slug)}</code> · API: <code>GET /api/skills/${e(s.slug)}</code></blockquote>
    ${renderMarkdown(s.body, { stripH1: true })}
  </article>
</div>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: `${s.title} — ${T(L, "QJarCode skill", "QJarCode skill")}`, description: (s.summary || s.title).slice(0, 160), path: `${href("skills", L)}/${slug}`, altPath: `${href("skills", other(L))}/${slug}`, active: "skills", body, jsonld: [{ "@context": "https://schema.org", "@type": "TechArticle", headline: s.title, description: s.summary, url: env.SITE_URL + `${href("skills", L)}/${slug}` }] });
}

// ------------------------------------------------------------------ MOBILE
export async function mobilePage(env: Env, L: Lang) {
  const rel = await releaseInfo(env);
  const body = `
<section class="hero"><div class="container hero-grid">
  <div>
    <span class="eyebrow"><b>Android</b> 7.0 – 16</span>
    <h1>${T(L, 'Terminalin <span class="grad">cebinde</span>.', 'Your terminal, <span class="grad">in your pocket</span>.')}</h1>
    <p class="lead">${T(L, "QJarCode mobil uygulaması terminal sohbetlerini canlı gösterir, izin isteklerini onaylatır, dosyaları indirir ve görev göndermeni sağlar.", "The QJarCode mobile app shows terminal chats live, lets you approve permission requests, download files and send tasks.")}</p>
    <div class="cta-row"><a class="btn btn-primary btn-xl" href="${apkHref(L)}" rel="nofollow">${icon("download")}${T(L, "APK İndir", "Download APK")} <span class="ver ver-dark">v${e(rel.apk_version)}${rel.apk_size ? " · " + e(fmtSize(rel.apk_size)) : ""}</span></a><a class="btn btn-ghost" href="${href("docs", L)}/${T(L, "mobil-eslestirme", "mobile-pairing")}">${T(L, "Eşleştirme rehberi", "Pairing guide")}</a></div>
  </div>
  <div class="hero-art"><div class="hero-frame glass glass-hi"><img src="/img/mobile.webp" alt="${T(L, "Telefon ve dizüstü arasında bağlantı", "Phone connected to laptop")}" width="1200" height="900" style="aspect-ratio:4/3"></div></div>
</div></section>
${apkPanel(L, rel)}
<section style="padding-top:10px"><div class="container"><div class="cards">
  ${[["phone", "Cam dock", "Glass dock", "Sohbetler, Görevler, Dosyalar, Bildirimler ve Profil — büyüme efektli.", "Chats, Tasks, Files, Notifications and Profile — with a magnify effect."],
     ["terminal", "Canlı terminal sohbetleri", "Live terminal chats", "Terminal ikonuyla işaretli, çevrimiçi göstergeli.", "Marked with a terminal icon, with an online indicator."],
     ["shield", "İzin kartları", "Permission cards", "Komut ve dosya izinlerini Onayla / Reddet.", "Approve / Deny command and file permissions."],
     ["download", "Dosya kartları", "File cards", "İndir'e dokun, İndirilenler'e kaydet.", "Tap Download, saved to Downloads."],
     ["clock", "Zamancı", "Zamancı", "Tarih/saat seç, doğal dille görev yaz.", "Pick a date/time, write a task in plain language."],
     ["qr", "QR tarayıcı", "QR scanner", "Terminal girişlerini onayla.", "Approve terminal sign-ins."],
     ["sparkles", "Kişisel bildirimler", "Personal notifications", "Seni adınla çağıran akıllı hatırlatmalar.", "Smart reminders that call you by name."],
     ["globe", "Türkçe & English", "Türkçe & English", "Türkçe varsayılan, tek dokunuşla İngilizce.", "Turkish by default, English with one tap."]]
    .map(([ic, a, b, c, d]) => `<article class="card glass reveal"><div class="ico">${icon(ic)}</div><h3>${T(L, a, b)}</h3><p>${T(L, c, d)}</p></article>`).join("")}
</div></div></section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Mobil uygulama — QJarCode Android", "Mobile app — QJarCode for Android"), description: T(L, "QJarCode Android uygulaması: terminal sohbetlerini canlı izle, izinleri onayla, dosya indir, görev zamanla. Android 7–16.", "QJarCode Android app: follow terminal chats live, approve permissions, download files, schedule tasks. Android 7–16."), path: href("mobile", L), altPath: href("mobile", other(L)), active: "mobile", body, jsonld: [{ ...softwareLd(env, L, rel.apk_version), operatingSystem: "Android 7.0+", downloadUrl: env.SITE_URL + apkHref(L), ...(rel.apk_size ? { fileSize: fmtSize(rel.apk_size) } : {}) }] });
}

// ------------------------------------------------------------------ TRAINING
export function trainingPage(env: Env, L: Lang) {
  const steps: [string, string, string, string, string?][] = [
    ["Sihirbazı başlat", "Start the wizard", "Terminalde /train yaz. Amacını (sohbet / kod), dilleri ve hedef boyutu seç.", "Type /train in the terminal. Choose the purpose (chat / code), languages and target size.", "/train"],
    ["Veri kaynakları", "Data sources", "Kendi dosyaların, BrainKit / arşiv bilgi kartları ve isteğe bağlı Hugging Face veri setleri.", "Your own files, BrainKit / archive knowledge cards and optional Hugging Face datasets.", "/brain pull   # 71 MB + 268 MB arşivler"],
    ["Donanım algılama", "Hardware detection", "CPU çekirdekleri, RAM ve CUDA / MPS / ROCm algılanır; model boyutu buna göre ölçeklenir. Termux'ta numpy motoru kullanılır.", "CPU cores, RAM and CUDA / MPS / ROCm are detected; model size scales accordingly. Termux uses the numpy engine."],
    ["Tokenizer + eğitim", "Tokenizer + training", "Byte-level BPE tokenizer kurulur, llama mimarisinde decoder PyTorch ile sıfırdan eğitilir. Checkpoint'ler sayesinde kaldığın yerden devam edersin.", "A byte-level BPE tokenizer is built and a llama-architecture decoder is trained from scratch in PyTorch. Checkpoints let you resume anytime."],
    ["GGUF dışa aktarım", "GGUF export", "Model gguf paketiyle F16 veya Q8_0 olarak ~/model-adi.gguf konumuna yazılır.", "The model is written with the gguf package as F16 or Q8_0 to ~/model-name.gguf.", "~/benim-modelim.gguf"],
    ["Test et", "Test it", "/test-model çalışma ortamını kurar (llama-cpp-python ya da dahili numpy GGUF motoru), modeli yükler ve bir test sorusu sorar.", "/test-model sets up a runtime (llama-cpp-python or the built-in numpy GGUF engine), loads the model and asks a test question.", "/test-model"],
    ["Paylaş", "Share", "/upload ile catbox (200 MB), litterbox, gofile, pixeldrain gibi yedeklerle yükle; dosya kartı telefonuna anında düşer.", "/upload sends it to catbox (200 MB) with litterbox, gofile, pixeldrain fallbacks; a file card appears on your phone instantly.", "/upload ~/benim-modelim.gguf"],
  ];
  const body = `
<section class="hero"><div class="container hero-grid">
  <div>
    <span class="eyebrow"><b>GGUF</b> llama · F16 · Q8_0</span>
    <h1>${T(L, 'Kendi modelini <span class="grad">sıfırdan</span> eğit.', 'Train your own model <span class="grad">from scratch</span>.')}</h1>
    <p class="lead">${T(L, "QJC, bilgisayarında küçük bir dil modelini baştan sona eğitir ve llama.cpp, LM Studio ya da Ollama ile kullanabileceğin bir GGUF dosyası üretir.", "QJC trains a small language model end-to-end on your machine and produces a GGUF file you can use with llama.cpp, LM Studio or Ollama.")}</p>
    <div class="cta-row"><a class="btn btn-primary" href="${href("download", L)}">${icon("download")}${T(L, "QJC'yi kur", "Install QJC")}</a></div>
    ${installBox("qjc  →  /train")}
  </div>
  <div class="hero-art"><div class="hero-frame glass glass-hi"><img src="/img/training.webp" alt="${T(L, "Maskot model eğitiyor", "Mascot training a model")}" width="1200" height="900" style="aspect-ratio:4/3"></div></div>
</div></section>
<section style="padding-top:10px"><div class="container" style="max-width:900px">
  <div class="section-head"><span class="kicker">${T(L, "Adım adım", "Step by step")}</span><h2>${T(L, "Eğitim rehberi", "Training guide")}</h2></div>
  <div class="steps">${steps.map(([a, b, c, d, code]) => `<div class="step glass reveal"><h3>${T(L, a, b)}</h3><p>${T(L, c, d)}</p>${code ? `<pre>${e(code)}</pre>` : ""}</div>`).join("")}</div>
</div></section>
<section><div class="container" style="max-width:900px">
  <div class="section-head"><span class="kicker">${T(L, "Donanım", "Hardware")}</span><h2>${T(L, "Ne beklemelisin?", "What to expect")}</h2><p>${T(L, "QJC hiçbir boyutu reddetmez; süre ve kalite konusunda dürüstçe uyarır, sonra senin seçimine göre devam eder.", "QJC never refuses a size; it warns honestly about time and quality, then proceeds as you choose.")}</p></div>
  <div class="glass" style="border-radius:20px;overflow:auto"><table class="hw">
    <thead><tr><th>${T(L, "Donanım", "Hardware")}</th><th>${T(L, "Önerilen boyut", "Suggested size")}</th><th>${T(L, "Tahmini süre", "Rough time")}</th></tr></thead>
    <tbody>
      <tr><td>Android Termux (numpy)</td><td>~1–5M ${T(L, "parametre", "params")}</td><td>${T(L, "saatler", "hours")}</td></tr>
      <tr><td>${T(L, "Dizüstü CPU, 8–16 GB RAM", "Laptop CPU, 8–16 GB RAM")}</td><td>~10–30M</td><td>${T(L, "1–6 saat", "1–6 hours")}</td></tr>
      <tr><td>Apple Silicon (MPS)</td><td>~30–80M</td><td>${T(L, "1–4 saat", "1–4 hours")}</td></tr>
      <tr><td>NVIDIA GPU (CUDA), 8 GB+</td><td>~50–150M</td><td>${T(L, "30 dk – 3 saat", "30 min – 3 hours")}</td></tr>
    </tbody></table></div>
  <p class="muted" style="margin-top:14px;font-size:.9rem">${T(L, "Süreler veri miktarına ve ayarlara göre değişir; tahminidir.", "Times depend on data and settings; rough estimates.")}</p>
  <div class="cta glass glass-hi" style="margin-top:40px"><div><h2 style="font-size:1.6rem">${T(L, "“Modelin ~/benim-modelim.gguf konumunda. Artık istediğin gibi kullanabilirsin.”", "“Your model is at ~/my-model.gguf. Use it however you like.”")}</h2><p class="muted">${T(L, "— QJC, eğitim bittiğinde", "— QJC, when training finishes")}</p></div><img src="/img/m/success.webp" alt="" width="240" height="240" loading="lazy"></div>
</div></section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Model eğitimi rehberi — Sıfırdan GGUF | QJarCode", "Model training guide — GGUF from scratch | QJarCode"), description: T(L, "QJarCode ile kendi dil modelini sıfırdan eğit: tokenizer, llama mimarisi, PyTorch/numpy, GGUF (F16/Q8_0) dışa aktarım ve test.", "Train your own language model from scratch with QJarCode: tokenizer, llama architecture, PyTorch/numpy, GGUF (F16/Q8_0) export and testing."), path: href("training", L), altPath: href("training", other(L)), active: "training", body, jsonld: [{ "@context": "https://schema.org", "@type": "HowTo", name: T(L, "QJarCode ile sıfırdan model eğitimi", "Train a model from scratch with QJarCode"), step: steps.map(([a, b, c, d]) => ({ "@type": "HowToStep", name: T(L, a, b), text: T(L, c, d) })) }] });
}

// ------------------------------------------------------------------ AUTH PAGES
function authShell(L: Lang, art: string, artText: string, inner: string) {
  return `<div class="container"><div class="auth glass glass-hi">
  <div class="auth-art"><div><img src="/img/m/${art}.webp" alt="" width="280" height="280"><p>${artText}</p></div></div>
  <div class="auth-form">${inner}</div>
</div></div>`;
}
export function loginPage(env: Env, L: Lang) {
  const body = authShell(L, "wave", T(L, "Tekrar hoş geldin! Ekip seni bekliyordu.", "Welcome back! The team missed you."), `
  <h1 style="font-size:2rem">${T(L, "Giriş yap", "Sign in")}</h1>
  <p class="muted">${T(L, "Hesabın yok mu?", "No account?")} <a href="${href("signup", L)}">${T(L, "Kayıt ol", "Sign up")}</a></p>
  <div class="msg err" data-msg></div>
  <form data-form="login" novalidate>
    <div class="field"><label for="email">E-posta</label><input id="email" name="email" type="email" autocomplete="email" required></div>
    <div class="field"><label for="password">${T(L, "Şifre", "Password")}</label><input id="password" name="password" type="password" autocomplete="current-password" required minlength="8"></div>
    <div class="field hidden" data-totp><label for="totp">${T(L, "Doğrulama kodu (Google Authenticator)", "Verification code (Google Authenticator)")}</label><input id="totp" name="totp" class="otp" inputmode="numeric" autocomplete="one-time-code" maxlength="6" pattern="\\d{6}"></div>
    <button class="btn btn-primary" style="width:100%" type="submit">${T(L, "Giriş yap", "Sign in")}</button>
  </form>
  <p class="form-foot"><a href="${href("reset", L)}">${T(L, "Şifreni mi unuttun?", "Forgot your password?")}</a></p>`);
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Giriş yap — QJarCode", "Sign in — QJarCode"), description: T(L, "QJarCode hesabına giriş yap.", "Sign in to your QJarCode account."), path: href("login", L), altPath: href("login", other(L)), body, scripts: ["/js/account.js?v=3"] });
}
export function signupPage(env: Env, L: Lang) {
  const body = authShell(L, "success", T(L, "Ekibe katıl — ilk görevin seni bekliyor.", "Join the team — your first task awaits."), `
  <h1 style="font-size:2rem">${T(L, "Hesap oluştur", "Create account")}</h1>
  <p class="muted">${T(L, "Zaten hesabın var mı?", "Already have an account?")} <a href="${href("login", L)}">${T(L, "Giriş yap", "Sign in")}</a></p>
  <div class="msg err" data-msg></div>
  <form data-form="signup" novalidate>
    <div class="field"><label for="name">${T(L, "Adın (yapay zekâ sana böyle hitap eder)", "Your name (the AI calls you this)")}</label><input id="name" name="name" autocomplete="name" required maxlength="60"></div>
    <div class="field"><label for="email">E-posta</label><input id="email" name="email" type="email" autocomplete="email" required></div>
    <div class="field"><label for="password">${T(L, "Şifre (en az 8 karakter)", "Password (min. 8 characters)")}</label><input id="password" name="password" type="password" autocomplete="new-password" required minlength="8"></div>
    <button class="btn btn-primary" style="width:100%" type="submit">${T(L, "Kayıt ol", "Sign up")}</button>
  </form>
  <p class="form-foot">${T(L, `Kayıt olarak <a href="${href("terms", L)}">Kullanım Koşulları</a>'nı ve <a href="${href("privacy", L)}">Gizlilik Politikası</a>'nı kabul edersin.`, `By signing up you accept the <a href="${href("terms", L)}">Terms</a> and <a href="${href("privacy", L)}">Privacy Policy</a>.`)}</p>`);
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Kayıt ol — QJarCode", "Sign up — QJarCode"), description: T(L, "Ücretsiz QJarCode hesabı oluştur.", "Create a free QJarCode account."), path: href("signup", L), altPath: href("signup", other(L)), body, scripts: ["/js/account.js?v=3"] });
}
export function resetPage(env: Env, L: Lang) {
  const body = authShell(L, "fix", T(L, "Sorun değil, birlikte düzeltelim.", "No worries, let's fix it together."), `
  <h1 style="font-size:2rem">${T(L, "Şifre sıfırla", "Reset password")}</h1>
  <div class="msg" data-msg></div>
  <form data-form="reset-request" novalidate>
    <p class="muted">${T(L, "6 haneli kod, hesabının oturum açık olduğu cihazlara (terminal veya telefon bildirimleri) gönderilir.", "A 6-digit code is sent to devices where you're signed in (terminal or phone notifications).")}</p>
    <div class="field"><label for="email">E-posta</label><input id="email" name="email" type="email" autocomplete="email" required></div>
    <button class="btn btn-primary" style="width:100%" type="submit">${T(L, "Kod gönder", "Send code")}</button>
  </form>
  <form data-form="reset-confirm" class="hidden" novalidate style="margin-top:10px">
    <div class="field"><label for="code">${T(L, "6 haneli kod", "6-digit code")}</label><input id="code" name="code" class="otp" inputmode="numeric" maxlength="6" required></div>
    <div class="field"><label for="np">${T(L, "Yeni şifre", "New password")}</label><input id="np" name="new_password" type="password" autocomplete="new-password" minlength="8" required></div>
    <button class="btn btn-primary" style="width:100%" type="submit">${T(L, "Şifreyi değiştir", "Change password")}</button>
  </form>
  <p class="form-foot"><a href="${href("login", L)}">← ${T(L, "Girişe dön", "Back to sign in")}</a></p>`);
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Şifre sıfırla — QJarCode", "Reset password — QJarCode"), description: T(L, "QJarCode şifreni sıfırla.", "Reset your QJarCode password."), path: href("reset", L), altPath: href("reset", other(L)), body, scripts: ["/js/account.js?v=3"], noindex: true });
}
export function accountPage(env: Env, L: Lang) {
  const body = `
<div class="container acc" data-account>
  <aside class="acc-side glass glass-hi">
    <img src="/img/m/wave.webp" alt="" width="110" height="110">
    <h2 style="font-size:1.4rem;margin:0" data-u="name">…</h2>
    <p class="muted" style="margin:4px 0 0" data-u="email"></p>
    <div class="tid" data-u="terminal_id" title="Terminal Account ID">QJC-····-····</div>
    <p class="muted" style="font-size:.85rem">${T(L, "Terminal Hesap ID — mobil eşleştirmede kullanılır.", "Terminal Account ID — used for mobile pairing.")}</p>
    <button class="btn btn-ghost btn-sm" data-logout style="width:100%">${T(L, "Çıkış yap", "Sign out")}</button>
  </aside>
  <div>
    <div class="msg" data-msg></div>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("user")}${T(L, "Profil", "Profile")}</h2>
      <form class="row" data-form="profile"><div class="field"><label for="pname">${T(L, "Görünen ad", "Display name")}</label><input id="pname" name="name" maxlength="60" required></div>
      <div class="field" style="flex:0 1 160px"><label for="plang">${T(L, "Dil", "Language")}</label><select id="plang" name="lang"><option value="tr">Türkçe</option><option value="en">English</option></select></div>
      <button class="btn btn-primary" type="submit">${T(L, "Kaydet", "Save")}</button></form>
    </section>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("laptop")}${T(L, "Cihazlar", "Devices")}</h2>
      <div data-devices><p class="muted">${T(L, "Yükleniyor…", "Loading…")}</p></div>
    </section>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("qr")}${T(L, "Terminal girişini onayla", "Approve a terminal sign-in")}</h2>
      <p class="muted">${T(L, "Terminalde /qr ile görünen kodu ya da bağlantıyı buraya yapıştır.", "Paste the code or link shown by /qr in your terminal.")}</p>
      <form class="row" data-form="qr-approve"><div class="field"><label for="qrc">${T(L, "QR kodu", "QR code")}</label><input id="qrc" name="code" required></div><button class="btn btn-primary" type="submit">${T(L, "Onayla", "Approve")}</button></form>
    </section>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("phone")}${T(L, "Terminal eşleştir", "Pair a terminal")}</h2>
      <p class="muted">${T(L, "Başka bir hesabın terminalini izlemek için Terminal ID ve PIN'i gir (terminalde /mobile).", "Enter a Terminal ID and PIN (from /mobile in the terminal) to follow another account's terminal.")}</p>
      <form class="row" data-form="pair"><div class="field"><label for="ptid">Terminal ID</label><input id="ptid" name="terminal_id" placeholder="QJC-XXXX-XXXX" required></div><div class="field" style="flex:0 1 160px"><label for="ppin">PIN</label><input id="ppin" name="pin" class="otp" inputmode="numeric" maxlength="6" required></div><button class="btn btn-primary" type="submit">${T(L, "Eşleştir", "Pair")}</button></form>
    </section>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("shield")}${T(L, "İki adımlı doğrulama (2FA)", "Two-factor authentication (2FA)")}</h2>
      <div data-2fa-off class="hidden"><p class="muted">${T(L, "Google Authenticator veya uyumlu bir uygulamayla hesabını koru.", "Protect your account with Google Authenticator or a compatible app.")}</p><button class="btn btn-violet" data-2fa-setup>${T(L, "2FA'yı aç", "Enable 2FA")}</button></div>
      <div data-2fa-setupbox class="hidden">
        <div class="qr-box"><div class="qr" data-2fa-qr></div><div><p>${T(L, "1. QR kodu Google Authenticator ile tara veya bu anahtarı yapıştır:", "1. Scan the QR code with Google Authenticator or paste this key:")}</p><div class="secret" data-2fa-secret></div><p style="margin-top:14px">${T(L, "2. Uygulamadaki 6 haneli kodu gir:", "2. Enter the 6-digit code from the app:")}</p>
        <form class="row" data-form="2fa-enable"><div class="field"><input name="code" class="otp" inputmode="numeric" maxlength="6" required aria-label="code"></div><button class="btn btn-primary" type="submit">${T(L, "Doğrula ve aç", "Verify & enable")}</button></form></div></div>
      </div>
      <div data-2fa-on class="hidden"><p><span class="on-dot on"></span>${T(L, "2FA açık. Girişte kod istenir.", "2FA is on. Sign-in requires a code.")}</p>
        <form class="row" data-form="2fa-disable"><div class="field"><label>${T(L, "Kapatmak için kod", "Code to disable")}</label><input name="code" class="otp" inputmode="numeric" maxlength="6" required></div><button class="btn btn-danger" type="submit">${T(L, "2FA'yı kapat", "Disable 2FA")}</button></form></div>
    </section>
    <section class="panel glass" style="padding:26px 28px"><h2>${icon("key")}${T(L, "Şifre değiştir", "Change password")}</h2>
      <form class="row" data-form="password"><div class="field"><label for="cp">${T(L, "Mevcut şifre", "Current password")}</label><input id="cp" name="current_password" type="password" autocomplete="current-password" required></div><div class="field"><label for="np2">${T(L, "Yeni şifre", "New password")}</label><input id="np2" name="new_password" type="password" autocomplete="new-password" minlength="8" required></div><button class="btn btn-primary" type="submit">${T(L, "Değiştir", "Change")}</button></form>
    </section>
    <section class="panel glass" style="padding:26px 28px;border-color:rgba(255,92,92,.25)"><h2>${icon("trash")}${T(L, "Hesabı sil", "Delete account")}</h2>
      <p class="muted">${T(L, "Tüm sohbetler, görevler, cihazlar, hafıza ve bildirimler kalıcı olarak silinir. Bu işlem geri alınamaz.", "All chats, tasks, devices, memory and notifications are permanently deleted. This cannot be undone.")}</p>
      <form class="row" data-form="delete"><div class="field"><label for="dp">${T(L, "Onay için şifren", "Your password to confirm")}</label><input id="dp" name="password" type="password" autocomplete="current-password" required></div><button class="btn btn-danger" type="submit">${T(L, "Hesabımı sil", "Delete my account")}</button></form>
    </section>
  </div>
</div>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Hesabım — QJarCode", "My account — QJarCode"), description: T(L, "QJarCode hesabını yönet: cihazlar, 2FA, şifre, hesap silme.", "Manage your QJarCode account: devices, 2FA, password, account deletion."), path: href("account", L), altPath: href("account", other(L)), body, scripts: ["/js/account.js?v=3"], noindex: true });
}

// ------------------------------------------------------------------ LEGAL
const LEGAL: Record<string, { tr: [string, string, string]; en: [string, string, string] }> = {
  license: {
    tr: ["Lisans", "QJarCode Proprietary License — tüm hakları saklıdır.", `# QJarCode Proprietary License

**Sürüm 1.0 · Tüm hakları saklıdır.**

QJarCode (QJar~Coder, QJC) yazılımı, mobil uygulaması, web sitesi, maskotları, görselleri, BrainKit içerikleri ve ilgili tüm materyaller ("Yazılım") QJarCode'a aittir ve telif hakkı yasalarıyla korunur.

## İzin verilenler
- Yazılımı resmi kanallardan (PyPI, GitHub Releases, bu web sitesi) **ücretsiz olarak indirmek, kurmak ve kişisel veya ticari projelerinde kullanmak**.
- Yazılımla ürettiğin çıktıların (yazdığın kod, eğittiğin modeller) tüm hakları **sana** aittir.

## Yasak olanlar
- Yazılımı veya bir bölümünü **yeniden dağıtmak**, satmak, kiralamak, alt lisanslamak.
- Kaynak kodu **değiştirmek**, türev çalışma oluşturmak, tersine mühendislik yapmak (yasaların açıkça izin verdiği haller hariç).
- Marka, logo ve maskotları izinsiz kullanmak.
- Hizmeti kötüye kullanmak, otomatik olarak aşırı yüklemek veya güvenlik önlemlerini aşmaya çalışmak.

## Depo
GitHub deposu yalnızca **dağıtım amaçlıdır**; herkese açık olması açık kaynak lisansı verildiği anlamına gelmez.

## Garanti reddi
Yazılım "OLDUĞU GİBİ" sunulur; açık veya örtük hiçbir garanti verilmez. QJarCode, kullanımdan doğan zararlardan sorumlu tutulamaz.

## Sona erme
Bu koşullara aykırı kullanım lisansı kendiliğinden sona erdirir.`],
    en: ["License", "QJarCode Proprietary License — all rights reserved.", `# QJarCode Proprietary License

**Version 1.0 · All rights reserved.**

The QJarCode (QJar~Coder, QJC) software, mobile app, website, mascots, images, BrainKit content and all related materials (the "Software") are owned by QJarCode and protected by copyright law.

## You may
- **Download, install and use** the Software free of charge, from official channels (PyPI, GitHub Releases, this website), in personal or commercial projects.
- All rights to the output you create with the Software (your code, the models you train) belong **to you**.

## You may not
- **Redistribute**, sell, rent or sublicense the Software or any part of it.
- **Modify** it, create derivative works or reverse-engineer it (except where law explicitly allows).
- Use the brand, logo or mascots without permission.
- Abuse the service, overload it automatically or try to bypass security measures.

## Repository
The GitHub repository exists **for distribution only**; being public does not grant an open-source license.

## Disclaimer
The Software is provided "AS IS" without warranties of any kind. QJarCode is not liable for damages arising from its use.

## Termination
Any use in breach of these terms terminates the license automatically.`],
  },
  privacy: {
    tr: ["Gizlilik Politikası", "QJarCode hangi verileri toplar, nasıl kullanır ve nasıl silebilirsin.", `# Gizlilik Politikası

Son güncelleme: Aralık 2026

## Topladığımız veriler
- **Hesap:** e-posta, görünen ad, şifre özeti (PBKDF2-SHA256), 2FA durumu, tercihler.
- **Cihazlar:** cihaz adı, istemci türü (cli/mobile/web), son görülme zamanı, terminalin çalışma klasörü ve durumu (sen paylaştığında).
- **Sohbetler ve görevler:** senkronize ettiğin mesajlar, dosya kartları (bağlantılar), zamanlanmış görevler, hafıza kayıtları ve kayıtlı promptlar.
- **Teknik:** kötüye kullanımı önlemek için IP tabanlı hız sınırlama sayaçları (kısa süreli).

## Nasıl kullanırız
- Hizmeti sunmak: senkronizasyon, eşleştirme, bildirimler.
- Yapay zekâ yanıtları için mesajların Google Gemini API'sine iletilir. Kişisel bildirimler son etkinliklerinden üretilir.
- Verilerini **satmayız** ve reklam için kullanmayız.

## Saklama ve güvenlik
Veriler Cloudflare altyapısında (D1, KV) tutulur. Oturum anahtarları yalnızca özet olarak saklanır. Yapay zekâ anahtarları sunucuda kalır.

## Hakların
[Hesabım](/hesap) sayfasından verilerini görebilir, cihazları iptal edebilir ve **hesabını tamamen silebilirsin**; silme tüm sohbet, görev, cihaz, hafıza ve bildirimleri kalıcı olarak kaldırır.

## İletişim
Sorular için GitHub deposunda bir konu (issue) açabilirsin.`],
    en: ["Privacy Policy", "What data QJarCode collects, how it's used and how to delete it.", `# Privacy Policy

Last updated: December 2026

## Data we collect
- **Account:** email, display name, password hash (PBKDF2-SHA256), 2FA status, preferences.
- **Devices:** device name, client type (cli/mobile/web), last seen, the terminal's working folder and status (when you share it).
- **Chats and tasks:** messages you sync, file cards (links), scheduled tasks, memory items and saved prompts.
- **Technical:** short-lived IP-based rate-limit counters to prevent abuse.

## How we use it
- To provide the service: sync, pairing, notifications.
- For AI replies your messages are sent to the Google Gemini API. Personal notifications are generated from your recent activity.
- We **do not sell** your data or use it for advertising.

## Storage and security
Data is stored on Cloudflare infrastructure (D1, KV). Session tokens are stored only as hashes. AI keys stay on the server.

## Your rights
From the [Account](/account) page you can see your data, revoke devices and **delete your account entirely**; deletion permanently removes all chats, tasks, devices, memory and notifications.

## Contact
Open an issue in the GitHub repository for questions.`],
  },
  terms: {
    tr: ["Kullanım Koşulları", "QJarCode hizmetini kullanma koşulları.", `# Kullanım Koşulları

QJarCode'u kullanarak bu koşulları kabul etmiş olursun.

1. **Hesap:** Bilgilerin doğru olmalı; hesabının güvenliğinden sen sorumlusun. 2FA kullanmanı öneririz.
2. **Kabul edilebilir kullanım:** Hizmeti yasa dışı amaçlarla, başkalarına zarar vermek, kötü amaçlı yazılım üretmek veya sistemlere izinsiz erişmek için kullanamazsın.
3. **Yapay zekâ çıktıları:** Üretilen kod ve metinler hatalı olabilir. Çalıştırmadan önce gözden geçirmek ve test etmek senin sorumluluğundadır. İzin modlarını dikkatli seç.
4. **Kullanım sınırları:** Adil kullanım için hız sınırları uygulanır (ör. dakikada 60 yapay zekâ isteği).
5. **Lisans:** Yazılım [QJarCode Proprietary License](/lisans) kapsamında sunulur.
6. **Değişiklikler:** Hizmet ve koşullar zaman zaman güncellenebilir; önemli değişiklikler duyurulur.
7. **Sorumluluk reddi:** Hizmet "olduğu gibi" sunulur; kesintisiz veya hatasız olacağı garanti edilmez.
8. **Fesih:** Koşulları ihlal eden hesaplar askıya alınabilir. Hesabını istediğin zaman silebilirsin.`],
    en: ["Terms of Service", "Terms for using the QJarCode service.", `# Terms of Service

By using QJarCode you agree to these terms.

1. **Account:** Keep your details accurate; you're responsible for your account's security. We recommend 2FA.
2. **Acceptable use:** Don't use the service for illegal purposes, to harm others, create malware or access systems without permission.
3. **AI output:** Generated code and text can be wrong. Reviewing and testing before running is your responsibility. Choose permission modes carefully.
4. **Usage limits:** Rate limits apply for fair use (e.g. 60 AI requests per minute).
5. **License:** The software is provided under the [QJarCode Proprietary License](/license).
6. **Changes:** The service and terms may be updated; significant changes will be announced.
7. **Disclaimer:** The service is provided "as is" without guarantees of uninterrupted or error-free operation.
8. **Termination:** Accounts violating these terms may be suspended. You can delete your account anytime.`],
  },
};
export function legalPage(env: Env, L: Lang, key: "license" | "privacy" | "terms") {
  const [title, desc, md] = LEGAL[key][L];
  const body = `<section class="page-hero" style="padding-bottom:20px"><div class="container"><img class="mascot-top" src="/img/m/idle.webp" alt="" width="120" height="120"></div></section>
<div class="container legal"><article class="prose glass">${renderMarkdown(md)}</article></div>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: `${title} — QJarCode`, description: desc, path: href(key, L), altPath: href(key, other(L)), body });
}

export function notFoundPage(env: Env, L: Lang, path: string) {
  const body = `<section class="page-hero" style="padding:90px 0 120px"><div class="container">
  <img class="mascot-top" src="/img/m/error.webp" alt="" width="160" height="160" style="width:160px">
  <h1>404</h1><p>${T(L, "Bu sayfayı bulamadık. Maskotumuz da şaşırdı.", "We couldn't find this page. Our mascot is surprised too.")}</p>
  <div class="cta-row" style="justify-content:center"><a class="btn btn-primary" href="${href("home", L)}">${T(L, "Ana sayfa", "Home")}</a><a class="btn btn-ghost" href="${href("docs", L)}">${T(L, "Belgeler", "Docs")}</a></div>
</div></section>`;
  return page({ lang: L, siteUrl: env.SITE_URL, title: T(L, "Sayfa bulunamadı — QJarCode", "Page not found — QJarCode"), description: T(L, "Sayfa bulunamadı.", "Page not found."), path, altPath: href("home", other(L)), body, noindex: true });
}

// ------------------------------------------------------------------ SEO files
export function sitemap(env: Env): string {
  const s = env.SITE_URL;
  const urls: { tr: string; en: string; pr: string; cf: string }[] = [];
  for (const k of ["home", "features", "download", "docs", "skills", "mobile", "training", "login", "signup", "privacy", "terms", "license"]) {
    urls.push({ tr: PAGES[k].tr, en: PAGES[k].en, pr: k === "home" ? "1.0" : ["login", "signup", "privacy", "terms", "license"].includes(k) ? "0.3" : "0.8", cf: "weekly" });
  }
  for (const d of DOCS) urls.push({ tr: `/belgeler/${d.tr.slug}`, en: `/docs/${d.en.slug}`, pr: "0.7", cf: "monthly" });
  for (const k of SKILLS) urls.push({ tr: `/skilller/${k.slug}`, en: `/skills/${k.slug}`, pr: "0.5", cf: "monthly" });
  const lastmod = new Date().toISOString().slice(0, 10);
  const entry = (loc: string, u: { tr: string; en: string; pr: string; cf: string }) =>
    `<url><loc>${s}${loc}</loc><lastmod>${lastmod}</lastmod><changefreq>${u.cf}</changefreq><priority>${u.pr}</priority><xhtml:link rel="alternate" hreflang="tr" href="${s}${u.tr}"/><xhtml:link rel="alternate" hreflang="en" href="${s}${u.en}"/><xhtml:link rel="alternate" hreflang="x-default" href="${s}${u.tr}"/></url>`;
  return `<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">\n${urls.map((u) => entry(u.tr, u) + "\n" + entry(u.en, u)).join("\n")}\n</urlset>\n`;
}
export function robots(env: Env): string {
  return `User-agent: *\nAllow: /\nDisallow: /api/\nDisallow: /hesap\nDisallow: /account\nDisallow: /sifre-sifirla\nDisallow: /reset-password\n\nSitemap: ${env.SITE_URL}/sitemap.xml\n`;
}
export function manifest() {
  return {
    name: "QJarCode", short_name: "QJC", description: "Build With QJC — Your AI Terminal Companion", start_url: "/", scope: "/", display: "standalone",
    background_color: "#07070A", theme_color: "#FF7A1A", lang: "tr",
    icons: [{ src: "/img/logo192.png", sizes: "192x192", type: "image/png" }, { src: "/img/logo512.png", sizes: "512x512", type: "image/png", purpose: "any maskable" }],
  };
}
export { meta };

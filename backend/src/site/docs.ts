export interface Doc { tr: { slug: string; title: string; desc: string; md: string }; en: { slug: string; title: string; desc: string; md: string }; group: "start" | "use" | "ref"; }

const API_TABLE = `| Method | Path | Auth | Notes |
|---|---|---|---|
| POST | \`/api/auth/signup\` | – | \`{email,password,name,client?,device_name?}\` → \`{token,user,device_id}\` |
| POST | \`/api/auth/login\` | – | \`{email,password,totp?,client,device_name}\` → \`{token,user,device_id}\` · 401 \`totp_required\` |
| POST | \`/api/auth/logout\` | ✓ | Revokes the current session |
| GET / PATCH | \`/api/me\` | ✓ | \`{user:{id,email,name,terminal_id,totp_enabled,created_at,prefs}}\` · PATCH \`{name?,prefs?}\` |
| POST | \`/api/auth/totp/setup\` · \`/enable\` · \`/disable\` | ✓ | setup → \`{secret,otpauth_uri,qr_svg}\`; enable/disable \`{code}\` |
| POST | \`/api/auth/password/change\` | ✓ | \`{current_password,new_password}\` |
| POST | \`/api/auth/reset/request\` · \`/reset/confirm\` | – | request \`{email}\` (code goes to signed-in devices' notifications); confirm \`{email,code,new_password}\` |
| POST | \`/api/auth/qr/start\` | – | → \`{code,qr_payload,expires_in:300,qr_svg}\` |
| GET | \`/api/auth/qr/poll?c=\` | – | → \`{status:"pending"|"approved"|"expired",token?,user?}\` (token returned once) |
| POST | \`/api/auth/qr/approve\` | ✓ | \`{code}\` (raw code or the full \`qjarcode://login?c=\` payload) |
| POST | \`/api/devices/pair/start\` | ✓ | → \`{pin,expires_in:600,terminal_id}\` |
| POST | \`/api/devices/pair/confirm\` | ✓ | \`{terminal_id,pin}\` → \`{ok,terminal}\` |
| GET / DELETE | \`/api/devices\` · \`/api/devices/:id\` | ✓ | \`[{id,client,device_name,online,last_seen,cwd,status,current,owner}]\` |
| POST | \`/api/devices/heartbeat\` | ✓ | \`{device_id?,cwd?,status?}\` → \`{device_id}\` (every 20 s) |
| GET / DELETE | \`/api/pairs\` · \`/api/pairs/:terminal_id\` | ✓ | Paired terminals / unpair |
| GET / POST | \`/api/chats\` | ✓ | \`[{id,title,origin,device_id,updated_at,last_message}]\` · POST \`{title,origin,device_id?}\` |
| GET / PATCH / DELETE | \`/api/chats/:id\` | ✓ | PATCH \`{title}\` |
| GET / POST | \`/api/chats/:id/messages\` | ✓ | GET \`?after=<seq>\` · POST \`{role,content,kind?,meta?,source}\` |
| GET / POST | \`/api/permissions\` · \`/api/permissions/:request_id\` | ✓ | POST \`{decision:"approve"|"deny"}\` |
| GET | \`/api/inbox?device_id=&after=<seq>\` | ✓ | → \`{cursor,messages,permissions,tasks}\` |
| GET | \`/api/events?after=<cursor>\` | ✓ | Long-poll ≤25 s → \`{cursor,events:[{type,data}]}\` |
| GET / POST | \`/api/tasks\` | ✓ | POST \`{prompt,run_at,repeat,timezone,chat_id?,device_id?}\` |
| PATCH / DELETE | \`/api/tasks/:id\` | ✓ | PATCH \`{prompt?,run_at?,repeat?,timezone?,status?}\` |
| POST | \`/api/tasks/:id/ack\` | ✓ | \`{status:"started"|"done"|"failed",result?}\` |
| GET / POST | \`/api/notifications\` · \`/:id/read\` · \`/read-all\` | ✓ | \`?after=<seq>\` |
| GET / POST / DELETE | \`/api/memory\` · \`/api/memory/:id\` | ✓ | POST \`{key,value}\` (upsert by key) |
| GET / POST / PATCH / DELETE | \`/api/prompts\` · \`/api/prompts/:id\` | ✓ | \`{title,body}\` |
| POST | \`/api/ai/chat\` | ✓ | \`{model?,messages,system?,stream?,temperature?}\` → \`{text,content,model,usage}\` or SSE |
| GET | \`/api/ai/model\` | – | \`{active_model,default_model}\` |
| GET | \`/api/skills\` · \`/api/skills/search?q=\` · \`/api/skills/:slug\` | – | Skill catalog / Markdown body |
| GET | \`/api/brain/releases\` · \`/api/release/latest\` | – | Download URLs, versions, apk sha256/size, changelog, min supported |
| GET | \`/api/release/check?platform=cli|android&version=\` | – | → \`{update_available,mandatory,latest,...}\` |
| DELETE | \`/api/account\` | ✓ | Optional \`{password}\`; deletes everything |`;

const MSG_KINDS = `| kind | meta |
|---|---|
| \`text\` | – |
| \`file\` | \`{name,size,url,host,sha256?,mime}\` |
| \`permission\` | \`{request_id,action,command?,path?,status:"pending"|"approved"|"denied"}\` |
| \`preview\` | \`{language,filename,code}\` |
| \`status\` | \`{agent_state:"idle|think|write|run|error|fix|success|sleep",task,progress}\` |
| \`task\` | free-form task info |`;

export const DOCS: Doc[] = [
  {
    group: "start",
    tr: { slug: "baslangic", title: "Hızlı başlangıç", desc: "QJarCode'u 2 dakikada kur, giriş yap ve ilk görevini ver.", md: `# Hızlı başlangıç

QJarCode (QJC), terminalinde çalışan; planlayan, kod yazan, çalıştıran, test eden ve sonuç raporlayan bir yapay zekâ kodlama yol arkadaşıdır. Bu rehber seni ilk görevine kadar götürür.

## 1. Kur

\`\`\`bash
pip install qjarcode
\`\`\`

Python 3.9+ yeterli. Linux, macOS, Windows ve Android Termux desteklenir.

## 2. Başlat

\`\`\`bash
qjc
\`\`\`

İlk açılışta dil, adın, tema ve izin modu sorulur. Ardından **Giriş yap**, **Kayıt ol** ya da **QR ile giriş** seçeneklerinden birini seç. QR ile girişte terminalde bir QR kodu belirir; telefonundaki QJarCode uygulamasıyla tarayıp onaylaman yeterli.

## 3. İlk görevin

Sohbet kutusuna doğal dille yaz:

\`\`\`text
Bu klasördeki Flask uygulamasına /health endpoint'i ekle ve testini yaz.
\`\`\`

QJC önce planı gösterir, gerekli dosyaları okur, değişiklikleri önerir, komut çalıştırmadan önce izin ister ve testleri çalıştırıp sonucu raporlar. Maskotlar ekranda düşünür, kod yazar, hata bulur, düzeltir ve başarıyı kutlar.

## 4. Telefonu bağla

\`/mobile\` komutu **Terminal Hesap ID**'ni (\`QJC-XXXX-XXXX\`) ve 6 haneli eşleştirme PIN'ini gösterir. Mobil uygulamada *Profil → Terminal eşleştir* bölümüne gir ve bunları yapıştır. Artık sohbetleri telefondan canlı izleyebilir, izin isteklerini onaylayabilir ve görev gönderebilirsin.

## Sonraki adımlar

- [Kurulum ayrıntıları](/belgeler/kurulum)
- [Tüm komutlar](/belgeler/komutlar)
- [Kendi modelini eğit](/model-egitimi)
` },
    en: { slug: "getting-started", title: "Getting started", desc: "Install QJarCode, sign in and run your first task in two minutes.", md: `# Getting started

QJarCode (QJC) is an AI coding companion that lives in your terminal: it plans, writes code, runs it, tests it and reports back. This guide takes you to your first task.

## 1. Install

\`\`\`bash
pip install qjarcode
\`\`\`

Python 3.9+ is all you need. Linux, macOS, Windows and Android Termux are supported.

## 2. Launch

\`\`\`bash
qjc
\`\`\`

On first run you pick a language, your name, a theme and a permission mode. Then choose **Sign in**, **Sign up** or **QR login**. With QR login a QR code appears in the terminal; scan and approve it with the QJarCode mobile app.

## 3. Your first task

Type in plain language:

\`\`\`text
Add a /health endpoint to the Flask app in this folder and write a test for it.
\`\`\`

QJC shows a plan, reads the relevant files, proposes edits, asks before running commands, runs the tests and reports the result. The mascots think, write code, hit errors, fix them and celebrate on screen.

## 4. Connect your phone

\`/mobile\` shows your **Terminal Account ID** (\`QJC-XXXX-XXXX\`) and a 6-digit pairing PIN. In the mobile app open *Profile → Pair terminal* and paste them. You can now follow chats live, approve permission requests and send tasks from your phone.

## Next steps

- [Installation details](/docs/installation)
- [All commands](/docs/commands)
- [Train your own model](/model-training)
` },
  },
  {
    group: "start",
    tr: { slug: "kurulum", title: "Kurulum", desc: "pip, Termux, Windows ve güncelleme talimatları.", md: `# Kurulum

## pip ile (önerilen)

\`\`\`bash
pip install -U qjarcode
qjc --version
\`\`\`

Komutlar: \`qjc\` ve \`qjarcode\` aynı uygulamayı açar.

## Android Termux

\`\`\`bash
pkg update && pkg install python git
pip install qjarcode
qjc
\`\`\`

Termux'ta model eğitimi PyTorch yerine dahili numpy motoruyla çalışır (daha yavaş ama tamamen yerel).

## Windows

PowerShell veya Windows Terminal'de:

\`\`\`powershell
py -m pip install qjarcode
qjc
\`\`\`

## Güncelleme

\`/update\` komutu ya da \`pip install -U qjarcode\`. Sağlık kontrolü için \`/doctor\`.

## Yapılandırma

Tüm ayarlar \`~/.qjarcode\` klasöründedir: \`config.toml\`, oturum anahtarı (\`token\`, 0600 izinli), sohbet önbelleği, skiller, modeller ve loglar.

> QJC hiçbir zaman Gemini API anahtarı tutmaz. Yapay zekâ çağrıları QJarCode sunucusu üzerinden, hesabınla güvenli şekilde yapılır.
` },
    en: { slug: "installation", title: "Installation", desc: "pip, Termux, Windows and update instructions.", md: `# Installation

## With pip (recommended)

\`\`\`bash
pip install -U qjarcode
qjc --version
\`\`\`

Both \`qjc\` and \`qjarcode\` launch the same app.

## Android Termux

\`\`\`bash
pkg update && pkg install python git
pip install qjarcode
qjc
\`\`\`

On Termux model training uses the built-in numpy engine instead of PyTorch (slower, fully local).

## Windows

In PowerShell or Windows Terminal:

\`\`\`powershell
py -m pip install qjarcode
qjc
\`\`\`

## Updating

Run \`/update\` or \`pip install -U qjarcode\`. Use \`/doctor\` for a health check.

## Configuration

Everything lives in \`~/.qjarcode\`: \`config.toml\`, the session token (\`token\`, mode 0600), chat cache, skills, models and logs.

> QJC never stores Gemini API keys. AI calls go through the QJarCode server, authenticated with your account.
` },
  },
  {
    group: "use",
    tr: { slug: "komutlar", title: "Slash komutları", desc: "Terminalde / ile açılan tüm komutların listesi.", md: `# Slash komutları

Giriş kutusuna \`/\` yazınca komut paleti açılır (Codex / Claude Code tarzı).

| Komut | Ne yapar |
|---|---|
| \`/help\` | Yardım ve kısayollar |
| \`/new\` · \`/chats\` · \`/resume\` | Yeni sohbet, sohbet listesi, devam et |
| \`/model\` | Aktif modeli gör / değiştir |
| \`/theme\` | gece · gündüz · amber · violet |
| \`/login\` · \`/signup\` · \`/qr\` · \`/logout\` | Hesap işlemleri |
| \`/mobile\` | Terminal Hesap ID + eşleştirme PIN'i + QR |
| \`/2fa\` | Google Authenticator ile iki adımlı doğrulama |
| \`/skills\` · \`/skill add <git-url>\` · \`/skill new\` | Skiller |
| \`/brain pull\` | Büyük beyin arşivlerini indir |
| \`/train\` · \`/test-model\` | Sıfırdan model eğit, GGUF'u test et |
| \`/upload\` | Dosya yükle, telefona kart olarak gönder |
| \`/tasks\` · \`/schedule\` | Zamanlanmış görevler (Zamancı) |
| \`/agents\` | Paralel alt ajanlar |
| \`/permissions\` | ask · auto-edit · full-auto |
| \`/memory\` | Yapay zekânın hatırlaması gerekenler |
| \`/clear\` · \`/export\` · \`/update\` · \`/doctor\` · \`/lang\` · \`/exit\` | Diğer |

BrainKit komutları da hazırdır: \`/plan\`, \`/debug\`, \`/review\`, \`/test\`, \`/security\`, \`/refactor\`, \`/deploy\`, \`/docs\`, \`/explain\` ve daha fazlası. Hepsini [Skiller](/skilller) sayfasında inceleyebilirsin.
` },
    en: { slug: "commands", title: "Slash commands", desc: "Every command available from the / palette.", md: `# Slash commands

Type \`/\` in the input to open the command palette (Codex / Claude Code style).

| Command | What it does |
|---|---|
| \`/help\` | Help and shortcuts |
| \`/new\` · \`/chats\` · \`/resume\` | New chat, list chats, resume |
| \`/model\` | Show / switch the active model |
| \`/theme\` | night · day · amber · violet |
| \`/login\` · \`/signup\` · \`/qr\` · \`/logout\` | Account |
| \`/mobile\` | Terminal Account ID + pairing PIN + QR |
| \`/2fa\` | Two-factor auth with Google Authenticator |
| \`/skills\` · \`/skill add <git-url>\` · \`/skill new\` | Skills |
| \`/brain pull\` | Download the large brain archives |
| \`/train\` · \`/test-model\` | Train a model from scratch, test the GGUF |
| \`/upload\` | Upload a file and send it to your phone as a card |
| \`/tasks\` · \`/schedule\` | Scheduled tasks (Zamancı) |
| \`/agents\` | Parallel subagents |
| \`/permissions\` | ask · auto-edit · full-auto |
| \`/memory\` | Things the AI should remember |
| \`/clear\` · \`/export\` · \`/update\` · \`/doctor\` · \`/lang\` · \`/exit\` | Misc |

BrainKit commands are built in too: \`/plan\`, \`/debug\`, \`/review\`, \`/test\`, \`/security\`, \`/refactor\`, \`/deploy\`, \`/docs\`, \`/explain\` and more. Browse them on the [Skills](/skills) page.
` },
  },
  {
    group: "use",
    tr: { slug: "mobil-eslestirme", title: "Mobil eşleştirme ve bulut kontrol", desc: "Telefonu terminale bağla, sohbetleri canlı izle, izinleri onayla.", md: `# Mobil eşleştirme ve bulut kontrol

## Eşleştirme

1. Terminalde \`/mobile\` yaz. **Terminal Hesap ID** (\`QJC-XXXX-XXXX\`) ve 10 dakika geçerli 6 haneli **PIN** görünür.
2. Mobil uygulamada *Profil → Terminal eşleştir*'e gir.
3. ID ve PIN'i yapıştır. Bitti.

Farklı bir hesapla da eşleştirebilirsin; o durumda telefon, terminal sahibinin cihazlarını ve sohbetlerini görür.

## Neler yapabilirsin?

- Terminal sohbetlerini **canlı** izle (listede terminal ikonu ile işaretlenir).
- Ajanın durumunu animasyonlu maskotla gör: düşünüyor, yazıyor, çalıştırıyor, hata, düzeltme, başarı.
- **İzin kartlarını** (komut çalıştırma, dosya yazma) *Onayla / Reddet* ile yanıtla.
- Kod önizleme kartlarını sözdizimi renklendirmesiyle oku.
- Dosya kartlarındaki **İndir** ile dosyayı telefonun *İndirilenler* klasörüne kaydet.
- Telefondan mesaj yaz: terminal 2 saniyede alır ve hemen çalışmaya başlar.

## Nasıl çalışır?

Terminal açıkken her 20 saniyede bir çevrimiçi sinyali gönderir ve gelen kutusunu 2 saniyede bir kontrol eder. Telefon ise canlı olay akışını dinler. Tüm veriler hesabına özeldir.
` },
    en: { slug: "mobile-pairing", title: "Mobile pairing & cloud control", desc: "Connect your phone to the terminal, follow chats live, approve permissions.", md: `# Mobile pairing & cloud control

## Pairing

1. Run \`/mobile\` in the terminal. You'll see your **Terminal Account ID** (\`QJC-XXXX-XXXX\`) and a 6-digit **PIN** valid for 10 minutes.
2. In the mobile app open *Profile → Pair terminal*.
3. Paste the ID and PIN. Done.

You can pair from a different account too; the phone then sees the terminal owner's devices and chats.

## What you can do

- Follow terminal chats **live** (marked with a terminal icon).
- Watch the agent state with an animated mascot: thinking, writing, running, error, fixing, success.
- Answer **permission cards** (run command, write file) with *Approve / Deny*.
- Read code preview cards with syntax highlighting.
- Tap **Download** on file cards to save into your phone's *Downloads*.
- Send a message from your phone: the terminal picks it up within 2 seconds.

## How it works

While open, the terminal sends a heartbeat every 20 seconds and polls its inbox every 2 seconds. The phone listens to a live event stream. All data is scoped to your account.
` },
  },
  {
    group: "use",
    tr: { slug: "zamanlanmis-gorevler", title: "Zamanlanmış görevler (Zamancı)", desc: "\"Yarın 12:00'de şunu yap\" — görevleri zamanla.", md: `# Zamanlanmış görevler — Zamancı

**Zamancı**, zamanlanmış görevleri taşıyan maskotumuz. Görevi okur, kelimeleri çantasına koyar, taşır ve bir saat çizer: *"Zamanlanmış görev ayarlandı"*.

## Terminalden

\`\`\`text
/schedule yarın 12:00 testleri çalıştır ve raporu telefona gönder
\`\`\`

## Telefondan

*Görevler* sekmesinde tarih/saat seç, doğal dille yaz. Tekrarlama: **yok**, **günlük**, **haftalık**.

## Kurallar

- Görev, zamanı geldiğinde terminal **açık ve çevrimiçi** ise çalışır. Terminal kapalıysa açıldığında teslim edilir.
- Saat dilimi görevle birlikte saklanır (varsayılan \`Europe/Istanbul\`).
- Sonuç görev kaydına ve ilgili sohbete yazılır; telefonda bildirim olarak görünür.
` },
    en: { slug: "scheduled-tasks", title: "Scheduled tasks (Zamancı)", desc: "\"Do this tomorrow at 12:00\" — schedule tasks.", md: `# Scheduled tasks — Zamancı

**Zamancı** is the mascot that carries scheduled tasks. It reads the task, packs the words into its bag, carries them off and draws a clock: *"Scheduled task set"*.

## From the terminal

\`\`\`text
/schedule tomorrow 12:00 run the tests and send the report to my phone
\`\`\`

## From your phone

Open the *Tasks* tab, pick a date/time and write in plain language. Repeat: **none**, **daily**, **weekly**.

## Rules

- A task runs when it is due **and** the terminal is open and online. If the terminal is closed it is delivered when it next comes online.
- The timezone is stored with the task (default \`Europe/Istanbul\`).
- The result is written to the task and its chat, and shows up as a notification on your phone.
` },
  },
  {
    group: "use",
    tr: { slug: "skill-sistemi", title: "Skill sistemi", desc: "Yerleşik BrainKit skilleri, git'ten skill ekleme ve yapay zekâya skill yazdırma.", md: `# Skill sistemi

Skiller, ajanın belirli işleri nasıl yapacağını anlatan Markdown talimatlarıdır.

## Yerleşik skiller

QJC, **BrainKit 3.7** ile gelir: komutlar, iş akışları, uzmanlık modülleri, çekirdek kurallar, politikalar ve şablonlar. Hepsi pakete gömülüdür ve [Skiller](/skilller) sayfasında aranabilir.

## Git'ten skill ekle

\`\`\`text
/skill add https://github.com/kullanici/benim-skillerim
\`\`\`

Claude Code / Codex skill depoları (\`SKILL.md\`, \`AGENTS.md\`, \`*.md\`) \`~/.qjarcode/skills\` içine kopyalanır ve **yeniden başlatmadan** yüklenir.

## Yapay zekâya skill yazdır

\`\`\`text
/skill new Django projelerinde migration incelemesi
\`\`\`

## Web'den

Web sitesindeki skiller ihtiyaç olduğunda indirilir. API: \`GET /api/skills\`, \`GET /api/skills/:slug\`, \`GET /api/skills/search?q=\`.
` },
    en: { slug: "skills-system", title: "Skill system", desc: "Built-in BrainKit skills, adding skills from git and AI-authored skills.", md: `# Skill system

Skills are Markdown instructions that tell the agent how to do specific jobs.

## Built-in skills

QJC ships with **BrainKit 3.7**: commands, workflows, specialist modules, core rules, policies and templates. They're bundled in the package and searchable on the [Skills](/skills) page.

## Add skills from git

\`\`\`text
/skill add https://github.com/user/my-skills
\`\`\`

Claude Code / Codex skill repos (\`SKILL.md\`, \`AGENTS.md\`, \`*.md\`) are copied into \`~/.qjarcode/skills\` and hot-loaded **without a restart**.

## Let the AI write a skill

\`\`\`text
/skill new Migration review for Django projects
\`\`\`

## From the web

Website skills are fetched on demand. API: \`GET /api/skills\`, \`GET /api/skills/:slug\`, \`GET /api/skills/search?q=\`.
` },
  },
  {
    group: "use",
    tr: { slug: "alt-ajanlar", title: "Alt ajanlar", desc: "Paralel çalışan, kendi bağlamı olan alt ajanlar.", md: `# Alt ajanlar

\`/agents\` ile büyük bir işi parçalara bölüp **paralel alt ajanlara** dağıtabilirsin. Her alt ajanın kendi bağlamı vardır; işini bitirince standart bir devir şemasıyla (hedef, yapılanlar, kanıtlar, açık konular) ana ajana rapor verir.

Örnek:

\`\`\`text
/agents 3 "API'yi incele" "testleri yaz" "README'yi güncelle"
\`\`\`

Ekranda maskotlar birbirine yürüyüp iş paslaşır. İzin kuralları alt ajanlar için de geçerlidir.
` },
    en: { slug: "subagents", title: "Subagents", desc: "Parallel workers with their own context.", md: `# Subagents

Use \`/agents\` to split a big job across **parallel subagents**. Each has its own context and reports back with a standard handoff schema (goal, what was done, evidence, open issues).

Example:

\`\`\`text
/agents 3 "review the API" "write tests" "update the README"
\`\`\`

On screen the mascots walk to each other and pass work along. Permission rules apply to subagents too.
` },
  },
  {
    group: "use",
    tr: { slug: "guvenlik", title: "Güvenlik: 2FA, QR giriş, izinler", desc: "İki adımlı doğrulama, QR ile giriş, izin modları ve veri güvenliği.", md: `# Güvenlik

## İki adımlı doğrulama (2FA)

Terminalde \`/2fa\` veya web'de [Hesabım](/hesap) sayfasından aç. QR kodu Google Authenticator (veya uyumlu bir uygulama) ile tara ya da uzun gizli anahtarı yapıştır, ardından 6 haneli kodu gir. Bundan sonra girişte kod istenir.

## QR ile giriş

Terminal \`/qr\` ile 5 dakika geçerli bir QR gösterir. Telefonundaki QJarCode uygulaması (oturum açık) bunu tarayıp onaylar; terminal otomatik giriş yapar. Şifre terminalde hiç yazılmaz.

## İzin modları

| Mod | Davranış |
|---|---|
| \`ask\` | Her komut, kod çalıştırma ve dosya yazımı için onay ister (varsayılan) |
| \`auto-edit\` | Dosya düzenlemeleri otomatik, komutlar için onay |
| \`full-auto\` | Hepsi otomatik — sadece güvendiğin projelerde |

İzin istekleri telefona da kart olarak düşer.

## Veri

- Şifreler PBKDF2-SHA256 (100.000 tur, kullanıcıya özel tuz) ile saklanır.
- Oturum anahtarları sunucuda yalnızca özet (hash) olarak tutulur.
- Yapay zekâ anahtarları yalnızca sunucuda bulunur; istemcilere hiç gönderilmez.
- Hesabını [Hesabım](/hesap) sayfasından tamamen silebilirsin.
` },
    en: { slug: "security", title: "Security: 2FA, QR login, permissions", desc: "Two-factor auth, QR login, permission modes and data security.", md: `# Security

## Two-factor authentication (2FA)

Enable it with \`/2fa\` in the terminal or on the [Account](/account) page. Scan the QR code with Google Authenticator (or a compatible app) or paste the long secret, then enter the 6-digit code. From then on sign-in asks for a code.

## QR login

\`/qr\` shows a QR code valid for 5 minutes. The QJarCode app on your phone (signed in) scans and approves it; the terminal signs in automatically. Your password is never typed in the terminal.

## Permission modes

| Mode | Behaviour |
|---|---|
| \`ask\` | Asks before every command, code execution and file write (default) |
| \`auto-edit\` | File edits automatic, commands need approval |
| \`full-auto\` | Everything automatic — only for projects you trust |

Permission requests also show up on your phone as cards.

## Data

- Passwords are stored with PBKDF2-SHA256 (100,000 iterations, per-user salt).
- Session tokens are stored only as hashes on the server.
- AI keys live only on the server and are never sent to clients.
- You can delete your account completely from the [Account](/account) page.
` },
  },
  {
    group: "ref",
    tr: { slug: "api", title: "API referansı", desc: "QJarCode REST API uç noktaları.", md: `# API referansı

Temel adres: \`https://qjc.qjarcode.workers.dev/api\`. JSON gövde, \`Authorization: Bearer <token>\` başlığı. Hatalar \`{error:{code,message}}\` biçimindedir ve uygun HTTP durum kodu döner.

${API_TABLE}

## Mesaj türleri

${MSG_KINDS}

## Notlar

- \`/api/inbox\`: \`after\` verilmezse veya 0 ise sadece güncel \`cursor\` döner (geçmiş tekrar oynatılmaz). Sonraki çağrılarda dönen \`cursor\`'u kullan. Zamanı gelen görevler her çağrıda \`tasks\` içinde teslim edilir; 10 dakika içinde \`ack\` gelmezse yeniden teslim edilir.
- \`/api/events\`: \`after\` yoksa anında güncel \`cursor\` döner. \`timeout\` (sn, ≤25) parametresi uzun beklemeyi kısaltır.
- \`/api/ai/chat\` akış modunda \`text/event-stream\` döner: \`data: {"delta":"..."}\` satırları ve son olarak \`data: [DONE]\`. Kullanıcı başına dakikada 60 istek sınırı vardır (429 + \`Retry-After\`).
- Zaman damgaları ISO 8601 (UTC) biçimindedir.
` },
    en: { slug: "api-reference", title: "API reference", desc: "QJarCode REST API endpoints.", md: `# API reference

Base URL: \`https://qjc.qjarcode.workers.dev/api\`. JSON bodies, \`Authorization: Bearer <token>\` header. Errors are \`{error:{code,message}}\` with a proper HTTP status.

${API_TABLE}

## Message kinds

${MSG_KINDS}

## Notes

- \`/api/inbox\`: when \`after\` is missing or 0 only the current \`cursor\` is returned (no history replay). Use the returned \`cursor\` on the next call. Due tasks are delivered in \`tasks\` on every call; without an \`ack\` within 10 minutes they are delivered again.
- \`/api/events\`: without \`after\` the current \`cursor\` is returned immediately. \`timeout\` (seconds, ≤25) shortens the long-poll.
- \`/api/ai/chat\` in stream mode returns \`text/event-stream\`: \`data: {"delta":"..."}\` lines and finally \`data: [DONE]\`. Rate limit: 60 requests/minute per user (429 + \`Retry-After\`).
- Timestamps are ISO 8601 (UTC).
` },
  },
  {
    group: "ref",
    tr: { slug: "sss", title: "Sıkça sorulan sorular", desc: "QJarCode hakkında sık sorulanlar.", md: `# Sıkça sorulan sorular

## QJarCode ücretli mi?
Kurulum ve kullanım ücretsizdir. Yazılım kapalı kaynaklıdır; depo yalnızca dağıtım içindir.

## Hangi modeli kullanıyor?
Varsayılan olarak Google Gemini'nin hızlı **flash-lite** ailesinin en güncel ücretsiz modeli. Model kaldırılırsa sunucu otomatik olarak en yeni uygun modele geçer.

## Kodum sunucuya gönderiliyor mu?
Sadece yapay zekâya gönderdiğin mesajlar ve ajanın okuduğu ilgili parçalar işlenir. Dosyaların bilgisayarında kalır; sohbetler hesabına senkronize edilir.

## İnternet olmadan çalışır mı?
Kendi eğittiğin GGUF modeli tamamen çevrimdışı çalıştırabilirsin (\`/test-model\`). Ajan özellikleri internet gerektirir.

## Hesabımı nasıl silerim?
[Hesabım](/hesap) → *Hesabı sil*. Tüm sohbetler, görevler, cihazlar ve hafıza kalıcı olarak silinir.
` },
    en: { slug: "faq", title: "Frequently asked questions", desc: "Common questions about QJarCode.", md: `# Frequently asked questions

## Is QJarCode free?
Installing and using it is free. The software is closed-source; the repository exists for distribution only.

## Which model does it use?
By default the newest free model in Google Gemini's fast **flash-lite** family. If a model is retired the server automatically switches to the newest suitable one.

## Is my code sent to the server?
Only the messages you send to the AI and the relevant snippets the agent reads are processed. Your files stay on your machine; chats sync to your account.

## Does it work offline?
Your own trained GGUF model runs fully offline (\`/test-model\`). Agent features need internet.

## How do I delete my account?
[Account](/account) → *Delete account*. All chats, tasks, devices and memory are permanently removed.
` },
  },
];

export const DOC_GROUPS = {
  start: { tr: "Başlarken", en: "Getting started" },
  use: { tr: "Kullanım", en: "Using QJC" },
  ref: { tr: "Referans", en: "Reference" },
};

export function findDoc(lang: "tr" | "en", slug: string): Doc | undefined {
  return DOCS.find((d) => d[lang].slug === slug);
}

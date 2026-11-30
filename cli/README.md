<p align="center">
  <img src="https://raw.githubusercontent.com/ThT0AltayHR/qjarcode/main/assets/brand/qjc-reference.png" alt="QJar~Coder — Terminal AI Assistant" width="760">
</p>

<h1 align="center">QJar~Coder (QJC)</h1>
<p align="center"><b>Build With QJC — Your AI Terminal Companion</b><br>
Plan · Code · Run · Tests · Success</p>

<p align="center">
  <a href="https://qjc.qjarcode.workers.dev">🌐 Website</a> ·
  <a href="https://github.com/ThT0AltayHR/qjarcode">GitHub</a> ·
  <a href="https://pypi.org/project/qjarcode/">PyPI</a> ·
  <a href="https://qjc.qjarcode.workers.dev/belgeler">Belgeler / Docs</a> ·
  <a href="https://qjc.qjarcode.workers.dev/mobil">📱 Mobil uygulama</a>
</p>

```bash
pip install qjarcode
qjc
```

---

## 🇹🇷 Türkçe

**QJar~Coder**, terminalinde yaşayan yapay zekâ kodlama arkadaşın. Projeni inceler, plan yapar, kodu yazar,
komutları çalıştırır, testleri koşar ve sonucu **kanıtla** raporlar. Siyah + turuncu "liquid glass" arayüzü,
birbirine yürüyüp konuşan sevimli piksel maskotları, telefonla eşleşen bulut senkronizasyonu ve
**kendi modelini sıfırdan eğitip GGUF olarak dışa aktarma** özelliğiyle gelir.

### Öne çıkanlar
- **Profesyonel TUI** (Textual): QJC logosu, animasyonlu maskot şeridi, sohbet paneli, `/` ile açılan
  filtrelenebilir komut paleti, durum çubuğu (model · klasör · izin modu · çevrimiçi/eşleşme).
- **Temalar:** `gece` (varsayılan), `gündüz`, `amber`, `violet` — `/theme` ile anında değiştir.
- **Maskotlar:** küçük turuncu piksel ajanlar (kare gözler, minik ağız, iki küçük anten). Düşünür, kod yazar,
  hata bulur, düzeltir, sevinir, uyur; birbirlerine yürüyüp konuşma balonlarıyla konuşurlar:
  *"Bu modeli neden bu kadar zor eğitiyorum…"*, *"Hata buldum, çözüyorum!"*, *"Başardık!"*
- **Ajan döngüsü:** dosya okuma/yazma/düzenleme, listeleme, arama (grep), komut çalıştırma, Python çalıştırma,
  web sayfası okuma, git, skill yükleme, beyin arşivinde arama ve **paralel alt ajanlar** (handoff şeması ile).
- **İzin sistemi:** `ask` / `auto-edit` / `full-auto`. İzin istekleri telefona da gider; terminalden ya da
  mobil uygulamadan onaylayabilirsin.
- **BrainKit 3.7 dahili:** sistem istemi paket içindeki BrainKit'ten kurulur; `/plan`, `/debug`, `/review`,
  `/test`, `/security`, `/refactor`, `/deploy`, `/docs`, `/explain` … komutları hazır. Yapay zekâ sana adınla hitap eder,
  `/memory` ile ona bir şeyleri hatırlatabilirsin.
- **Büyük beyin arşivleri:** `/brain pull` ile 30.000 + 108.000 kartlık arşivler indirilir, yerelde
  SQLite FTS ile indekslenir ve ajan tarafından aranır.
- **Skill'ler:** BrainKit dahili skill'leri, web sitesindeki skill kataloğu ve `/skill add <git-url>` ile
  **herhangi bir Claude Code / Codex skill deposu** (SKILL.md, AGENTS.md, *.md). Yeniden başlatmaya gerek yok.
  `/skill new` ile yapay zekâya yeni skill yazdır.
- **Bulut + mobil:** `/login`, `/signup`, `/qr` (terminalde QR, telefonla tara), Google Authenticator ile **2FA**
  (`/2fa`), `/mobile` ile **Terminal Account ID + eşleştirme PIN'i**. Sohbetler senkronize olur; telefondan
  gönderilen görevler terminalde canlı çalışır.
- **Zamancı:** `/schedule yarın 12:00 testleri çalıştır` — Zamancı koşarak gelir, yazdığın kelimeleri tek tek
  çantasına koyar, çantayı sırtlayıp götürür; ardından maskotlar bir saat çizer: *"Zamanlanmış görev ayarlandı"*.
- **Kendi modelini eğit — `/train`:** amaç (sohbet/kod), diller, boyut, veri kaynakları (kendi dosyaların,
  BrainKit + arşiv kartları, isteğe bağlı HuggingFace veri setleri). Donanım algılanır (CPU, RAM, CUDA/ROCm/MPS).
  Byte-level BPE tokenizer + **llama mimarili decoder sıfırdan** eğitilir (PyTorch; torch yoksa saf numpy —
  Termux dahil). Checkpoint/devam, sonra **GGUF** (F16 / Q8_0 / F32) olarak `~/<model-adı>.gguf` dosyasına yazılır.
  Boyut yüzünden asla reddetmez: süre ve kalite konusunda dürüstçe uyarır, senin seçiminle devam eder.
- **`/test-model`:** llama-cpp-python varsa onunla, yoksa dahili numpy GGUF çalışma zamanıyla modeli yükler,
  bir test sorusu sorar, cevabı gösterir: *"Modelin ~/<ad>.gguf konumunda. Artık istediğin gibi kullanabilirsin."*
  Dışa aktarılan GGUF dosyaları gerçek **llama.cpp** ile yüklenip doğrulanmıştır.
- **`/upload`:** catbox.moe (≤200 MB) → litterbox (≤1 GB) → gofile.io → pixeldrain → 0x0.st yedekleriyle yükler ve
  dosyayı mobil sohbete indirilebilir kart olarak gönderir (eğitimden sonra otomatik).
- **Otomatik güncelleme:** her açılışta (2 sn, arka planda) yeni sürüm kontrol edilir; varsa
  *"Yeni sürüm X var, şimdi güncelleyeyim mi? (E/h)"* diye sorar, PyPI'dan günceller (pip / pipx / uv / Termux)
  ve kendini yeniden başlatır. `/update`, `qjc update`, ayar: `auto_update = ask | always | never`.

### Kurulum
```bash
pip install qjarcode                 # çekirdek (hafif)
pip install "qjarcode[train]"        # + PyTorch, tokenizers, gguf, numpy (model eğitimi)
pip install "qjarcode[lite]"         # + sadece numpy (Termux / torch'suz eğitim)
pip install "qjarcode[llama]"        # + llama-cpp-python (GGUF çalıştırma)
```
Linux, macOS, Windows ve Android **Termux** üzerinde çalışır. Python 3.9+.

Termux:
```bash
pkg install python git
pip install "qjarcode[lite]"
qjc
```

### Komutlar
| Komut | Açıklama |
|---|---|
| `/help` | Komutlar ve kısayollar |
| `/new`, `/chats`, `/resume <id>` | Sohbet yönetimi |
| `/model [ad]` | Aktif modeli göster / değiştir (varsayılan sunucu tarafında `gemini-3.5-flash-lite`) |
| `/theme [gece\|gündüz\|amber\|violet]` | Tema |
| `/login`, `/signup`, `/qr`, `/logout` | Hesap |
| `/mobile` | Terminal Account ID + eşleştirme PIN'i + QR |
| `/2fa [disable]` | Google Authenticator ile iki adımlı doğrulama |
| `/skills`, `/skill add <git-url>`, `/skill new`, `/skill rm <ad>` | Skill'ler |
| `/brain pull \| status \| search <sorgu>` | Beyin arşivleri |
| `/train`, `/test-model`, `/upload` | Model eğitimi, test, yükleme |
| `/schedule <ne zaman> <ne>`, `/tasks` | Zamanlanmış görevler (Zamancı) |
| `/agents <görev1> \| <görev2>` | Paralel alt ajanlar |
| `/permissions [ask\|auto-edit\|full-auto]` | İzin modu |
| `/memory [anahtar=değer]` | Hafıza |
| `/clear`, `/export`, `/update`, `/doctor`, `/lang`, `/egitim`, `/exit` | Diğer |
| `/plan`, `/debug`, `/review`, `/test`, `/security`, `/refactor`, `/deploy`, `/docs`, `/explain` … | BrainKit komutları |

Kısayollar: `/` palet · `↑↓` seç · `Tab` tamamla · `Ctrl+C` durdur · `Ctrl+L` temizle · `Ctrl+D` çık.

### Terminal komutları (betik / CI)
```bash
qjc --version
qjc doctor                         # kurulum + bağlantı teşhisi
qjc login | signup | qr | logout | mobile | 2fa
qjc run "testleri çalıştır ve hataları düzelt" -y
qjc train --name benim-modelim --size tiny --minutes 10 --quant f16 --test
qjc test-model ~/benim-modelim.gguf --question "Merhaba!"
qjc upload ~/benim-modelim.gguf
qjc brain pull && qjc brain search "gguf export"
qjc skill add https://github.com/anthropics/skills
qjc schedule "yarın 09:00 bağımlılıkları güncelle"
qjc update            # ya da: qjc update --set-mode always|ask|never
```

### Gizlilik ve güvenlik
CLI hiçbir zaman Gemini anahtarı tutmaz; tüm yapay zekâ çağrıları QJC sunucusu üzerinden yapılır. Oturum anahtarı
`~/.qjarcode/token` dosyasında (0600) saklanır. Dosya yazma ve komut çalıştırma izin moduna tabidir.

---

## 🇬🇧 English

**QJar~Coder** is an AI coding companion that lives in your terminal. It inspects your project, plans, writes
code, runs commands and tests, and reports results **with evidence**. It ships with a black + orange liquid-glass
TUI, cute animated pixel mascots, cloud sync with a paired mobile app, and the ability to **train your own model
from scratch and export it as GGUF**.

### Highlights
- **Professional Textual TUI** with logo header, animated mascot strip, chat pane, `/` command palette with
  filtering and a status bar. Themes: `gece` (dark, default), `gündüz` (light), `amber`, `violet`.
- **Agent loop** over the QJC backend (Gemini, model chosen server-side) with JSON tool calling: read/write/edit
  files, list, grep, run commands, run Python, fetch web pages, git, load skills, search the brain archives, and
  spawn **parallel subagents** that return structured handoffs.
- **Permissions:** `ask` / `auto-edit` / `full-auto`; requests are mirrored to your phone so you can approve there.
- **BrainKit 3.7 built in** (system prompt + `/plan`, `/debug`, `/review`, `/test`, `/security` … commands);
  the AI addresses you by name and remembers facts saved with `/memory`.
- **Brain archives:** `/brain pull` downloads 138K knowledge cards (GitHub release `brain-3.7`) and indexes them
  locally for retrieval.
- **Skills:** bundled BrainKit skills, the website catalog, and `/skill add <git-url>` for any Claude Code / Codex
  skill repository (SKILL.md, AGENTS.md, *.md) — hot-loaded without restart. `/skill new` lets the AI author one.
- **Cloud & mobile:** email sign-in/up, terminal QR login, TOTP 2FA (Google Authenticator), Terminal Account ID +
  pairing PIN, chat sync, live remote tasks from your phone, scheduled tasks.
- **Zamancı** animates scheduled tasks: runs to the input, packs your words into a bag one by one, carries it
  away, and the mascots draw a clock — *"Scheduled task set"*.
- **`/train`** builds a byte-level BPE tokenizer and trains a **llama-architecture decoder from scratch**
  (PyTorch on CUDA/ROCm/MPS/CPU, or pure numpy on Termux), auto-scaled to your hardware but never refusing your
  choice, with checkpoints/resume, then exports **GGUF** (F16/Q8_0/F32) to `~/<model-name>.gguf`.
  **`/test-model`** runs it with llama-cpp-python or the built-in numpy runtime. Exports are verified to load in
  real llama.cpp.
- **`/upload`** with catbox → litterbox → gofile → pixeldrain → 0x0.st fallbacks; the file appears as a download
  card in the mobile chat.
- **Auto-update:** non-blocking check on every start; asks before updating from PyPI (pip/pipx/uv/Termux aware) and
  restarts itself. `/update`, `qjc update`, config `auto_update = ask | always | never`.

### Install
```bash
pip install qjarcode            # core
pip install "qjarcode[train]"   # + torch, tokenizers, gguf, numpy
pip install "qjarcode[lite]"    # + numpy only (Termux / no-torch training)
pip install "qjarcode[llama]"   # + llama-cpp-python
qjc
```
Works on Linux, macOS, Windows and Android Termux. Python ≥ 3.9.

---

## License
**QJarCode Proprietary License** — free to install and use; no redistribution or modification.
See [LICENSE](https://github.com/ThT0AltayHR/qjarcode/blob/main/cli/LICENSE). © 2026 Muhammed (ThT0AltayHR).

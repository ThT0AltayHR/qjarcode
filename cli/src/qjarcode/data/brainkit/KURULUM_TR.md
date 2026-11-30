# QJar~Coder BrainKit 3.7 — Türkçe kurulum rehberi

Bu ZIP, QJar~Coder'ın davranış kurallarını ve yazılım geliştirme iş akışlarını modüllere ayırır. Tek başına bir yapay zekâ modeli veya çalışan CLI uygulaması değildir. Kullandığın terminal uygulamasının bir modele ve dosya/terminal/test araçlarına bağlanması gerekir.

## İçerik

- `brain.md`: ana beyin/anayasa dosyası; önceki sürümdeki ana içerik korunmuştur.
- `core/`: isteği anlama, karar döngüsü, planlama ve iletişim.
- `modules/`: proje keşfi, web, backend, mobil, Unity, Cloudflare, test, hata ayıklama ve diğer uzmanlıklar.
- `policies/`: izinler, güvenlik, gizli anahtarlar, terminal ve dosya işlemleri.
- `commands/`: `/inspect`, `/plan`, `/build`, `/test`, `/debug`, `/review`, `/deploy` gibi komut davranışları.
- `workflows/`: özellik geliştirme, hata çözme, canlı test, sürüm ve güvenlik incelemesi akışları.
- `schemas/`: görev, plan, araç çağrısı, test raporu ve bellek JSON şemaları.
- `tools/qjc_brain.py`: prompt derleme, paket doğrulama ve değerlendirme vakalarını listeleme aracı.
- `build/`: profillere göre önceden derlenmiş başlangıç promptları.

## Termux / Linux üzerinde doğrulama

```bash
python --version
python tools/qjc_brain.py validate
python tools/qjc_brain.py build-prompt --profile coding --output build/qjc-system-prompt.md
python tools/qjc_brain.py eval
```

Python 3.10 veya üzeri önerilir. Yardımcı araç standart Python kütüphanesini kullanır; pip paketi kurmak zorunda değilsin.

## Profil seçimi

- `minimal`: küçük bağlam pencereli modeller.
- `coding`: günlük yazılım geliştirme için varsayılan.
- `fullstack`: web arayüzü, backend, API ve veri tabanı.
- `mobile`: Android, Flutter, React Native ve Expo.
- `game-dev`: Unity ve oyun geliştirme.
- `security-review`: yetkili savunma amaçlı güvenlik incelemesi.
- `research`: kaynak ve kanıt odaklı araştırma.
- `maintenance`: hata düzeltme, bakım ve sürüm yükseltme.

Örnek:

```bash
python tools/qjc_brain.py build-prompt --profile mobile --output build/mobile-prompt.md
```

## Kendi CLI aracına bağlama

1. `integrations/TOOL_ADAPTER_CONTRACT.md` dosyasını oku.
2. Gerçekten mevcut olan model, dosya sistemi, terminal, Git, web ve test araçlarını host uygulamanda tanımla.
3. `runtime/CONTEXT_ASSEMBLY.md` kurallarına göre her istekte yalnızca gerekli modülleri yükle.
4. Gizli anahtarları `.env`/secret store gibi host tarafında korunan alanda tut; prompt veya Git deposuna yazma.
5. Silme, production deploy, dış sistemlere yazma ve maliyet doğuran işlemler için onay kontrolünü model dışında, host kodunda uygula.
6. `eval/cases.json` içindeki davranış vakalarını bağladığın gerçek modelle dene.

## Önemli sınır

`QJar~Coder-3.7-pro-max` profil adıdır. Bağladığın temel modelin gerçek zekâsını, bağlam uzunluğunu veya araç yeteneklerini yükseltmez. `validate` paket yapısını kontrol eder; gerçek model davranışının doğrulandığı anlamına gelmez. Canlı test için çalışan uygulama ve gerçek test araçları gerekir.

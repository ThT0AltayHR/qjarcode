# QJar~Coder — Android (Flutter)

Premium mobile companion for the QJC terminal agent. Package `com.qjarcode.app`, Android 7.0 (API 24) → Android 16.

- Liquid-glass UI, macOS-style magnifying dock, animated pixel QJC mascots (think / write / error / fix / success …)
- Chats (terminal ↔ mobile) with live long-poll `/api/events` + polling fallback, remote tasks, permission cards, code previews, file downloads into public `Download/QJarCode`
- QR approval of CLI logins, terminal pairing (Terminal Account ID + PIN), scheduled tasks with **Zamancı**
- Local notifications (WorkManager 15 min), in-app auto-update (`/api/release/check`, sha256-verified APK, package installer)
- Turkish (default) + English

Build: `flutter pub get && flutter analyze && flutter test && flutter build apk --release`.
CI (`.github/workflows/android.yml`) signs with the release keystore from repository secrets, runs emulator smoke tests (API 24 & 34) and publishes `QJarCode.apk` on `v*` tags.

QJarCode Proprietary License — all rights reserved.

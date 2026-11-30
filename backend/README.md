# QJarCode backend (Cloudflare Worker)

Serves the website **and** the REST API at https://qjc.qjarcode.workers.dev.

- `src/index.ts` — entry: static files, website routes (SSR), `/api/*`, cron.
- `src/api.ts` — REST API (auth, TOTP, QR login, pairing, devices, chats/messages, permissions, inbox, events long-poll, tasks, notifications, memory, prompts, AI proxy, skills, releases, account deletion).
- `src/ai.ts` — Gemini proxy: `GEMINI_KEY_1..15` round-robin, retry next key on 429/5xx/403, model auto-fallback (lists models, picks newest free flash-lite, stores `active_model` in KV).
- `src/release.ts` — `/api/release/latest` + `/api/release/check` (KV `release` override → GitHub releases + PyPI JSON fallback, cached 10 min).
- `src/cron.ts` — every 30 min: housekeeping + personalised AI notifications (max 3/day/user).
- `src/site/*` — website (TR primary, EN aliases), docs, skills browser, account pages; `public/` — CSS/JS/images (bundled into the script by `scripts/build-static.mjs`).
- `src/generated/skills.json` — BrainKit 3.7 catalog (`npm run build` regenerates from the BrainKit folder).
- `migrations/` — D1 schema. `tests/e2e_test.py` — end-to-end test against the deployed URL.

## Deploy

```bash
npm install
npm run build            # skills.json + static bundle
npx wrangler d1 migrations apply qjc-db --remote
npx wrangler deploy
python3 tests/e2e_test.py https://qjc.qjarcode.workers.dev
```

Secrets (never in the repo): `GEMINI_KEY_1` … `GEMINI_KEY_15`, optional `ADMIN_KEY` (enables `POST /api/admin/cron` for testing).

Release metadata override: put JSON into KV key `release`, e.g.
`{"cli_version":"1.0.1","apk_version":"1.0.1","apk_version_code":2,"apk_sha256":"…","apk_size":52428800,"changelog_tr":"…","changelog_en":"…","min_supported_cli":"1.0.0","min_supported_apk_code":1}`.

Note: Cloudflare blocks requests with the default `Python-urllib` User-Agent on this zone — clients must send their own `User-Agent`.

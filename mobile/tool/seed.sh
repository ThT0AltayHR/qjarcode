#!/usr/bin/env bash
# Creates a throwaway QJarCode test account on the live backend and seeds a
# terminal chat, a mobile chat and a scheduled task, so the emulator smoke test
# can sign in and screenshot real, populated screens.
# Writes EMAIL / PASSWORD to ./seed.env (consumed by smoke.sh).
set -euo pipefail
API="${QJC_API:-https://qjc.qjarcode.workers.dev/api}"
UA="QJarCode-CI/1.0 (+github-actions)"
RID="$(date +%s)$RANDOM"
EMAIL="ci-${RID}@ci.qjarcode.test"
PASSWORD="Ci-$(openssl rand -hex 8)-Qjc1"
j() { curl -fsS -A "$UA" -H 'Content-Type: application/json' "$@"; }
TOKEN=$(j -X POST "$API/auth/signup" -d "{\"email\":\"$EMAIL\",\"password\":\"$PASSWORD\",\"name\":\"Test Pilot\",\"client\":\"cli\",\"device_name\":\"ci-seed\"}" | python3 -c 'import sys,json;print(json.load(sys.stdin)["token"])')
AUTH=(-H "Authorization: Bearer $TOKEN")
C1=$(j "${AUTH[@]}" -X POST "$API/chats" -d '{"title":"Model eğitimi (terminal)","origin":"terminal"}' | python3 -c 'import sys,json;d=json.load(sys.stdin);print((d.get("chat") or d)["id"])')
j "${AUTH[@]}" -X POST "$API/chats/$C1/messages" -d '{"role":"user","content":"Küçük bir kod modeli eğit","source":"terminal"}' >/dev/null
j "${AUTH[@]}" -X POST "$API/chats/$C1/messages" -d '{"role":"assistant","content":"Tamam! Donanımı kontrol ediyorum, sonra tokenizer kuruyorum.","source":"terminal"}' >/dev/null
j "${AUTH[@]}" -X POST "$API/chats/$C1/messages" -d '{"role":"event","kind":"preview","content":"train.py","meta":{"language":"python","filename":"train.py","code":"for step in range(100):\n    loss = model(batch)\n    loss.backward()"},"source":"terminal"}' >/dev/null || true
C2=$(j "${AUTH[@]}" -X POST "$API/chats" -d '{"title":"Fikirler","origin":"mobile"}' | python3 -c 'import sys,json;d=json.load(sys.stdin);print((d.get("chat") or d)["id"])')
j "${AUTH[@]}" -X POST "$API/chats/$C2/messages" -d '{"role":"user","content":"Yarın README yazalım","source":"mobile"}' >/dev/null
RUN_AT=$(python3 -c 'import datetime as d;print((d.datetime.now(d.timezone.utc)+d.timedelta(days=1)).strftime("%Y-%m-%dT09:00:00Z"))')
j "${AUTH[@]}" -X POST "$API/tasks" -d "{\"prompt\":\"README dosyasını güncelle\",\"run_at\":\"$RUN_AT\",\"repeat\":\"none\",\"timezone\":\"Europe/Istanbul\"}" >/dev/null || true
printf 'EMAIL=%s\nPASSWORD=%s\n' "$EMAIL" "$PASSWORD" > seed.env
echo "seeded $EMAIL (chats $C1, $C2)"

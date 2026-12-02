#!/usr/bin/env bash
# Emulator smoke test: install, launch intro, open sign-in, sign in with the
# seeded CI account (seed.env), walk the dock tabs and screenshot each screen.
# Fails on a crash, a dead process, or if the signed-in home never appears.
set -u
API="${API:-x}"
PKG=com.qjarcode.app
HERE="$(cd "$(dirname "$0")" && pwd)"
UI="python3 $HERE/ui.py"
mkdir -p shots
shot() { adb exec-out screencap -p > "shots/$1_api${API}.png"; $UI dump "shots/$1_api${API}.xml" >/dev/null 2>&1 || true; }
fail() { echo "SMOKE FAIL: $*"; adb logcat -d > "shots/logcat_api${API}.txt"; exit 1; }

adb wait-for-device
adb install -r -g QJarCode.apk || adb install -r QJarCode.apk || fail "install"
adb shell pm list packages | grep -q "$PKG" || fail "package missing"
adb shell appops set $PKG REQUEST_INSTALL_PACKAGES allow >/dev/null 2>&1 || true
# Pixel Launcher (google_apis images) ANRs under CI load and steals focus.
adb shell pm disable-user --user 0 com.google.android.apps.nexuslauncher >/dev/null 2>&1 || true
adb logcat -c
adb shell am start -W -n $PKG/.MainActivity
sleep 10
shot 01_intro
$UI has "Giriş Yap" --wait 20 || fail "intro buttons not visible"
shot 02_intro_full

# open sign-in (retry the tap once if the screen did not change)
for i in 1 2; do
  $UI tap "Giriş Yap" || true
  sleep 4
  $UI has "class:EditText" --wait 6 && break
done
$UI has "class:EditText" || fail "sign-in screen did not open"
shot 03_signin

if [ -f seed.env ]; then
  . ./seed.env
  $UI field 0 "$EMAIL" || fail "email field"
  $UI field 1 "$PASSWORD" || fail "password field"
  adb shell input keyevent 111 || true   # ESC hides the keyboard
  sleep 1
  shot 04_signin_filled
  $UI tap "Giriş Yap" --last || fail "submit"
  # permissions onboarding (first sign-in) → continue
  if $UI has "Devam et" --wait 20; then shot 05_permissions; $UI tap "Devam et"; sleep 3; fi
  $UI has "Sohbetler" --wait 25 || { shot 06_home_missing; fail "signed-in home (Sohbetler) not shown"; }
  sleep 4
  shot 06_chats
  n=0
  for tab in "Görevler" "Dosyalar" "Bildirimler" "Profil"; do
    n=$((n+1))
    if $UI tap "$tab" --last; then sleep 4; shot "07_tab${n}"; fi
  done
  $UI tap "Sohbetler" --last && sleep 3
  if $UI tap "Model eğitimi"; then sleep 5; shot 08_chat_detail; adb shell input keyevent 4; sleep 2; fi
else
  echo "no seed.env - signed-in part skipped"
fi

adb logcat -d > "shots/logcat_api${API}.txt"
PID2=$(adb shell pidof $PKG | tr -d '\r')
echo "pid after=$PID2"
if grep -E "FATAL EXCEPTION|AndroidRuntime: Process: $PKG" "shots/logcat_api${API}.txt"; then fail "crash detected"; fi
[ -n "$PID2" ] || fail "app process not running"
echo "SMOKE OK"

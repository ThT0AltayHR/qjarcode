#!/usr/bin/env python3
"""Tiny uiautomator helper for the emulator smoke test.

  ui.py dump <out.xml>                       dump the current UI tree
  ui.py tap  <label> [--last] [--wait N]     tap the node whose text/content-desc contains <label>
  ui.py field <index> <text>                 tap the N-th EditText (0-based, top to bottom) and type text
  ui.py has  <label> [--wait N]              exit 0 if a node with <label> is on screen
"""
import re, subprocess, sys, time
import xml.etree.ElementTree as ET


def sh(*a):
    return subprocess.run(["adb", "shell", *a], capture_output=True, text=True).stdout


def dump(path="/tmp/ui.xml"):
    for _ in range(3):
        sh("uiautomator", "dump", "/sdcard/ui.xml")
        subprocess.run(["adb", "pull", "/sdcard/ui.xml", path], capture_output=True)
        try:
            return ET.parse(path).getroot()
        except Exception:
            time.sleep(1)
    return ET.Element("hierarchy")


def bounds(n):
    m = re.findall(r"\d+", n.get("bounds", ""))
    return tuple(map(int, m)) if len(m) == 4 else None


def find(root, label):
    out = []
    by_class = label.startswith("class:")
    if by_class:
        label = label[6:]
    for n in root.iter("node"):
        t = (n.get("text") or "") + " " + (n.get("content-desc") or "") + " " + (n.get("hint") or "")
        if by_class:
            t = n.get("class") or ""
        b = bounds(n)
        if label.lower() in t.lower() and b and b[2] > b[0] and b[3] > b[1]:
            out.append((n, b))
    return out


def center(b):
    return (b[0] + b[2]) // 2, (b[1] + b[3]) // 2


SYSTEM_DIALOGS = ("isn't responding", "yanıt vermiyor", "keeps stopping", "has stopped")


def dismiss_system_dialogs(root):
    """Emulators often show a launcher/System UI ANR dialog over the app; press Wait."""
    for n in root.iter("node"):
        if (n.get("package") or "") == "com.qjarcode.app":
            continue
        t = (n.get("text") or "").lower()
        if any(k in t for k in SYSTEM_DIALOGS):
            for label in ("Wait", "Bekle", "OK", "Close app"):
                hits = [(m, b) for m, b in find(root, label) if (m.get("package") or "") != "com.qjarcode.app"]
                if hits:
                    x, y = center(hits[0][1])
                    print(f"ui: dismissing system dialog '{t}' via '{label}'")
                    sh("input", "tap", str(x), str(y))
                    time.sleep(1.5)
                    return True
    return False


def wait_for(label, secs):
    end = time.time() + secs
    while True:
        root = dump()
        if dismiss_system_dialogs(root):
            root = dump()
        hits = find(root, label)
        if hits or time.time() > end:
            return hits
        time.sleep(1.5)


def main():
    a = sys.argv[1:]
    wait = float(a[a.index("--wait") + 1]) if "--wait" in a else 0
    if a[0] == "dump":
        dump(a[1]); return
    if a[0] in ("tap", "has"):
        hits = wait_for(a[1], wait)
        if not hits:
            print(f"ui: '{a[1]}' not found"); sys.exit(1)
        if a[0] == "has":
            print(f"ui: found '{a[1]}'"); return
        n, b = hits[-1] if "--last" in a else hits[0]
        x, y = center(b)
        print(f"ui: tap '{a[1]}' at {x},{y} bounds={b}")
        sh("input", "tap", str(x), str(y)); return
    if a[0] == "field":
        idx, text = int(a[1]), a[2]

        def fields():
            root = dump()
            if dismiss_system_dialogs(root):
                root = dump()
            return sorted([(bounds(n), n) for n in root.iter("node") if "EditText" in (n.get("class") or "") and bounds(n)], key=lambda t: t[0][1])

        fs = fields()
        if len(fs) <= idx:
            print(f"ui: only {len(fs)} text fields"); sys.exit(1)
        x, y = center(fs[idx][0])
        # `input text` drops characters on newer emulators when a long string is
        # sent at once, so type in short chunks and verify the field afterwards.
        for attempt in range(3):
            sh("input", "tap", str(x), str(y)); time.sleep(0.8)
            sh("input", "keyevent", "KEYCODE_MOVE_END")
            sh("input", "keyevent", *(["KEYCODE_DEL"] * (len(text) + 8)))
            step = 6 if attempt == 0 else 3
            for i in range(0, len(text), step):
                sh("input", "text", text[i:i + step].replace(" ", "%s"))
                time.sleep(0.25 if attempt == 0 else 0.6)
            time.sleep(0.6)
            fs = fields()
            got = (fs[idx][1].get("text") or "") if len(fs) > idx else ""
            is_pw = len(fs) > idx and fs[idx][1].get("password") == "true"
            ok = (len(got) == len(text)) if is_pw else (got == text)
            if ok:
                print(f"ui: typed into field {idx} (attempt {attempt + 1})"); return
            print(f"ui: field {idx} has {len(got)} chars, expected {len(text)} - retyping")
        print(f"ui: could not type into field {idx}"); sys.exit(1)
    print(__doc__); sys.exit(2)


if __name__ == "__main__":
    main()

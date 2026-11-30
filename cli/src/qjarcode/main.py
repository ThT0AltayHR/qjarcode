"""Entry point for `qjc` / `qjarcode`.

`qjc` with no arguments opens the TUI. Subcommands give a scriptable, headless interface.
"""
from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
import time
from pathlib import Path
from typing import List, Optional

from . import GITHUB, PYPI, TAGLINE, WEBSITE, __version__


def _utf8_stdio() -> None:
    for s in (sys.stdout, sys.stderr):
        try:
            s.reconfigure(encoding="utf-8", errors="replace")  # type: ignore[attr-defined]
        except Exception:
            pass


def _session():
    from .session import Session

    return Session()


def _print_perm_asker(req) -> None:
    ans = input(f"\n⚠ İzin: {req.action}: {req.detail}\n  [e]vet / [h]ep / [r]eddet > ").strip().lower()
    req.resolve({"e": "approve", "y": "approve", "evet": "approve", "h": "always", "a": "always"}.get(ans, "deny"))


def cmd_doctor(a) -> int:
    from .doctor import format_checks, run

    checks = run(online=not a.offline)
    print(f"QJar~Coder {__version__} — doctor\n")
    print(format_checks(checks))
    return 1 if any(s == "fail" for s, _, _ in checks) else 0


def cmd_login(a) -> int:
    from .api import ApiError

    s = _session()
    email = a.email or input("E-posta: ")
    pw = a.password or os.environ.get("QJARCODE_PASSWORD") or getpass.getpass("Şifre: ")
    try:
        u = s.login(email, pw, a.totp or "")
    except ApiError as e:
        if e.code == "totp_required":
            code = input("2FA kodu: ")
            u = s.login(email, pw, code)
        else:
            print(f"✗ {e.message}")
            return 1
    print(f"✓ {u.get('name') or email} olarak giriş yapıldı · {u.get('terminal_id', '')}")
    s.cloud.stop()
    return 0


def cmd_signup(a) -> int:
    from .api import ApiError

    s = _session()
    name = a.name or input("İsim: ")
    email = a.email or input("E-posta: ")
    pw = a.password or os.environ.get("QJARCODE_PASSWORD") or getpass.getpass("Şifre (min 8): ")
    try:
        u = s.signup(email, pw, name)
    except ApiError as e:
        print(f"✗ {e.message}")
        return 1
    print(f"✓ Hesap oluşturuldu: {u.get('name')} · Terminal Account ID {u.get('terminal_id', '')}")
    s.cloud.stop()
    return 0


def cmd_qr(a) -> int:
    from .qr import render

    s = _session()
    d = s.qr_start()
    print(render(d.get("qr_payload") or f"qjarcode://login?c={d['code']}"))
    print(f"\nKod: {d.get('code')} — QJC mobil uygulamasıyla tara ve onayla.")
    end = time.time() + float(d.get("expires_in", 300))
    while time.time() < end:
        u = s.qr_poll(d["code"])
        if u is not None:
            print(f"✓ {u.get('name')} olarak giriş yapıldı")
            s.cloud.stop()
            return 0
        time.sleep(2)
    print("✗ QR süresi doldu")
    return 1


def cmd_logout(a) -> int:
    _session().logout()
    print("✓ Çıkış yapıldı")
    return 0


def cmd_mobile(a) -> int:
    from .qr import render

    s = _session()
    if not s.signed_in:
        print("Önce giriş yap: qjc login")
        return 1
    d = s.pairing()
    print(f"Terminal Account ID: {d.get('terminal_id')}\nEşleştirme PIN'i:    {d.get('pin')}  ({int(d.get('expires_in', 600)) // 60} dk)\n")
    print(render(f"qjarcode://pair?t={d.get('terminal_id')}&p={d.get('pin')}"))
    return 0


def cmd_2fa(a) -> int:
    from .qr import render

    s = _session()
    if not s.signed_in:
        print("Önce giriş yap: qjc login")
        return 1
    if a.disable:
        s.api.totp_disable(a.code or input("Kod: "))
        print("✓ 2FA kapatıldı")
        return 0
    d = s.api.totp_setup()
    print(render(d["otpauth_uri"]))
    sec = d["secret"]
    print("\nGoogle Authenticator → Kurulum anahtarı gir:\n  " + " ".join(sec[i:i + 4] for i in range(0, len(sec), 4)))
    code = a.code or input("\nUygulamadaki 6 haneli kod: ")
    s.api.totp_enable(code.strip())
    print("✓ 2FA etkin")
    return 0


def cmd_run(a) -> int:
    from .permissions import PermissionManager

    s = _session()
    if a.yes:
        s.perms.mode = "full-auto"
    s.perms.asker = _print_perm_asker
    if a.mode:
        s.perms.mode = a.mode

    def ev(kind, d):
        if kind == "tool_call":
            print(f"⚙ {d['tool']} {json.dumps(d.get('args', {}), ensure_ascii=False)[:160]}", file=sys.stderr)
        elif kind == "say":
            print(f"◆ {d.get('text')}", file=sys.stderr)

    s.on_event = ev
    s.start_cloud()
    prompt = " ".join(a.prompt) if a.prompt else sys.stdin.read()
    print(s.ask(prompt))
    s.cloud.flush(3)
    s.cloud.stop()
    return 0


def cmd_train(a) -> int:
    from .train.trainer import TrainSpec, run

    spec = TrainSpec(name=a.name, purpose=a.purpose, size=a.size, paths=a.paths or [], use_brainkit=not a.no_brainkit,
                     use_archive=not a.no_archive, hf_datasets=a.hf or [], steps=a.steps, max_minutes=a.minutes,
                     quant=a.quant, backend=a.backend, resume=not a.fresh, batch_size=a.batch or 0)
    last = [0.0]

    def prog(d):
        if time.time() - last[0] > 1 or d["step"] == d["total"]:
            last[0] = time.time()
            print(f"  adım {d['step']}/{d['total']}  loss {d['loss']:.3f}  {d.get('tok_s', 0):,.0f} tok/s", flush=True)

    res = run(spec, progress=prog, log=lambda m: print("•", m, flush=True))
    print(json.dumps({k: v for k, v in res.items() if k != "cfg"}, ensure_ascii=False, indent=1, default=str))
    if a.test:
        return cmd_test_model(argparse.Namespace(path=res["gguf"], question=None, runtime="auto", max_tokens=48))
    return 0


def cmd_test_model(a) -> int:
    from .i18n import t
    from .train.infer import Runtime, chat_prompt

    p = Path(os.path.expanduser(a.path))
    rt = Runtime(p, prefer=a.runtime)
    q = a.question or "Merhaba! Kendini kısaca tanıtır mısın?"
    print(f"Çalışma zamanı: {rt.kind}\nSoru: {q}\nYanıt: ", end="", flush=True)
    rt.generate(chat_prompt(q), max_tokens=a.max_tokens, on_token=lambda s: print(s, end="", flush=True))
    shown = str(p).replace(str(Path.home()), "~")
    print("\n\n" + t("model_ready", path=shown))
    return 0


def cmd_upload(a) -> int:
    from .upload import upload

    meta = upload(a.path, log=lambda s: print(s, file=sys.stderr))
    print(json.dumps(meta, indent=1))
    s = _session()
    if s.signed_in:
        s.cloud.post("assistant", f"📦 {meta['name']}", "file", meta, sync=True)
    return 0


def cmd_brain(a) -> int:
    from . import brain

    if a.action == "pull":
        def prog(k, d, t):
            print(f"\r{k}: {d / 1e6:.0f}/{t / 1e6:.0f} MB" if t else f"\r{k}: {d:,}", end="", flush=True)

        brain.pull(progress=prog)
        print(f"\n✓ {brain.archive_status()}")
    elif a.action == "search":
        q = " ".join(a.query)
        for h in brain.search_brainkit(q, 4):
            print(f"[brainkit] {h['rel']} — {h['title']}")
        for h in brain.search_archive(q, a.limit):
            print(f"[{h['score']}] {h['id']} — {h['title']}")
    elif a.action == "prompt":
        print(brain.build_prompt_bundle(a.profile))
    elif a.action == "validate":
        errs, warns = brain.validate()
        print("VALIDATION: " + ("PASS" if not errs else "FAIL"))
        for e in errs:
            print("ERROR:", e)
        return 1 if errs else 0
    else:
        print(json.dumps(brain.archive_status(), indent=1))
    return 0


def cmd_skill(a) -> int:
    from . import skills

    if a.action == "add":
        dest, loaded = skills.add_from_git(a.arg)
        print(f"✓ {len(loaded)} skill → {dest}: " + ", ".join(s.slug for s in loaded))
    elif a.action in ("rm", "remove"):
        print("✓ silindi" if skills.remove(a.arg) else "bulunamadı")
    elif a.action == "show":
        s = skills.find(a.arg)
        print(s.body() if s else "bulunamadı")
    else:
        for s in skills.installed_skills():
            print(f"{s.slug:<30} {s.summary[:80]}")
        print(f"+ {len(skills.builtin_skills())} BrainKit built-in skills")
    return 0


def cmd_schedule(a) -> int:
    s = _session()
    task = s.schedule(" ".join(a.text))
    print(f"⏰ Zamanlanmış görev ayarlandı · {task.get('run_at')} · {task.get('prompt')} ({task.get('_where')})")
    return 0


def cmd_update(a) -> int:
    from . import updater
    from .api import Api
    from .config import Config, load_token

    cfg = Config()
    if a.set_mode:
        cfg.set("auto_update", a.set_mode)
        print(f"auto_update = {a.set_mode}")
        return 0
    info = updater.check(Api(cfg.get("api_base"), load_token()), timeout=5)
    if not info["update_available"]:
        print(f"✓ En güncel sürüm ({__version__})")
        return 0
    print(f"Yeni sürüm: {info['latest']} (şu an {__version__})")
    if a.check:
        return 0
    if not a.yes and not updater.yes(input(updater.prompt_text(info["latest"]))):
        return 0
    ok = updater.run_update()
    print("✓ Güncellendi" if ok else "✗ Güncelleme başarısız")
    return 0 if ok else 1


def startup_update_prompt(cfg) -> bool:
    """Non-TUI start (e.g. `qjc run`): ask on the console. Returns True when re-exec is needed."""
    from . import updater
    from .api import Api
    from .config import load_token

    if updater.should_skip() or cfg.get("auto_update") == "never" or not sys.stdin.isatty():
        return False
    info = updater.check(Api(cfg.get("api_base"), load_token()), timeout=2)
    if not info["update_available"]:
        return False
    if cfg.get("auto_update") == "ask" and not updater.yes(input(updater.prompt_text(info["latest"]))):
        return False
    return updater.run_update()


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(prog="qjc", description=f"QJar~Coder — {TAGLINE}\n{WEBSITE} · {GITHUB} · {PYPI}",
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--version", "-V", action="version", version=f"qjarcode {__version__}")
    p.add_argument("--no-update-check", action="store_true", help="skip the startup update check")
    p.add_argument("--onboarding", action="store_true", help="show first-run onboarding again")
    sub = p.add_subparsers(dest="cmd")
    d = sub.add_parser("doctor", help="diagnose install & connectivity"); d.add_argument("--offline", action="store_true"); d.set_defaults(fn=cmd_doctor)
    x = sub.add_parser("login"); x.add_argument("--email"); x.add_argument("--password"); x.add_argument("--totp"); x.set_defaults(fn=cmd_login)
    x = sub.add_parser("signup"); x.add_argument("--email"); x.add_argument("--password"); x.add_argument("--name"); x.set_defaults(fn=cmd_signup)
    sub.add_parser("qr", help="QR login").set_defaults(fn=cmd_qr)
    sub.add_parser("logout").set_defaults(fn=cmd_logout)
    sub.add_parser("mobile", help="Terminal Account ID + pairing PIN").set_defaults(fn=cmd_mobile)
    x = sub.add_parser("2fa"); x.add_argument("--disable", action="store_true"); x.add_argument("--code"); x.set_defaults(fn=cmd_2fa)
    x = sub.add_parser("run", help="run one agent task headless"); x.add_argument("prompt", nargs="*")
    x.add_argument("-y", "--yes", action="store_true", help="full-auto permissions"); x.add_argument("--mode", choices=["ask", "auto-edit", "full-auto"]); x.set_defaults(fn=cmd_run)
    x = sub.add_parser("train", help="train a model from scratch → GGUF")
    x.add_argument("--name", default="qjc-model"); x.add_argument("--purpose", choices=["chat", "code"], default="chat")
    x.add_argument("--size", default="auto"); x.add_argument("--paths", nargs="*"); x.add_argument("--hf", nargs="*")
    x.add_argument("--no-brainkit", action="store_true"); x.add_argument("--no-archive", action="store_true")
    x.add_argument("--steps", type=int, default=0); x.add_argument("--minutes", type=float, default=10.0)
    x.add_argument("--quant", choices=["f32", "f16", "q8_0"], default="f16"); x.add_argument("--backend", choices=["auto", "torch", "numpy"], default="auto")
    x.add_argument("--batch", type=int); x.add_argument("--fresh", action="store_true"); x.add_argument("--test", action="store_true"); x.set_defaults(fn=cmd_train)
    x = sub.add_parser("test-model"); x.add_argument("path"); x.add_argument("--question"); x.add_argument("--runtime", choices=["auto", "llama.cpp", "numpy"], default="auto")
    x.add_argument("--max-tokens", type=int, default=48); x.set_defaults(fn=cmd_test_model)
    x = sub.add_parser("upload"); x.add_argument("path"); x.set_defaults(fn=cmd_upload)
    x = sub.add_parser("brain"); x.add_argument("action", choices=["pull", "status", "search", "prompt", "validate"]); x.add_argument("query", nargs="*")
    x.add_argument("--limit", type=int, default=8); x.add_argument("--profile", default="coding"); x.set_defaults(fn=cmd_brain)
    x = sub.add_parser("skill"); x.add_argument("action", choices=["list", "add", "rm", "remove", "show"]); x.add_argument("arg", nargs="?", default=""); x.set_defaults(fn=cmd_skill)
    x = sub.add_parser("schedule"); x.add_argument("text", nargs="+"); x.set_defaults(fn=cmd_schedule)
    x = sub.add_parser("update", help="update qjarcode from PyPI"); x.add_argument("-y", "--yes", action="store_true")
    x.add_argument("--check", action="store_true"); x.add_argument("--set-mode", choices=["ask", "always", "never"]); x.set_defaults(fn=cmd_update)
    return p


def main(argv: Optional[List[str]] = None) -> int:
    _utf8_stdio()
    args = build_parser().parse_args(argv)
    if args.no_update_check:
        os.environ["QJARCODE_SKIP_UPDATE_CHECK"] = "1"
    if getattr(args, "fn", None):
        try:
            return int(args.fn(args) or 0)
        except KeyboardInterrupt:
            return 130
        except Exception as e:
            from .api import ApiError

            if isinstance(e, ApiError):
                print(f"✗ API {e.status} {e.code}: {e.message}", file=sys.stderr)
                return 1
            raise
    from .tui.app import run_app

    return run_app(onboarding=True if args.onboarding else None)


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())

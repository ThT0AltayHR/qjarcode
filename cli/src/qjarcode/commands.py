"""Slash-command registry (shared by the palette, /help and the dispatcher)."""
from __future__ import annotations

from typing import Dict, List, Tuple

from . import brain

# name: (args hint, tr description, en description)
BUILTIN: Dict[str, Tuple[str, str, str]] = {
    "help": ("", "Komutları ve kısayolları göster", "Show commands and shortcuts"),
    "new": ("", "Yeni sohbet başlat", "Start a new chat"),
    "chats": ("", "Bulut sohbetlerini listele", "List cloud chats"),
    "resume": ("<id>", "Bir sohbete devam et", "Resume a chat"),
    "model": ("[ad]", "Aktif modeli göster / değiştir", "Show / set the model"),
    "theme": ("[gece|gündüz|amber|violet]", "Temayı değiştir", "Switch theme"),
    "login": ("", "E-posta ile giriş yap", "Sign in with email"),
    "signup": ("", "Hesap oluştur", "Create an account"),
    "qr": ("", "QR ile giriş (mobil uygulamayla tara)", "Sign in via QR (scan with the app)"),
    "logout": ("", "Çıkış yap", "Sign out"),
    "mobile": ("", "Terminal Account ID + eşleştirme PIN'i", "Terminal Account ID + pairing PIN"),
    "2fa": ("[disable]", "Google Authenticator ile 2FA kur", "Set up 2FA with Google Authenticator"),
    "skills": ("", "Skill'leri listele", "List skills"),
    "skill": ("add <git-url> | new <açıklama> | rm <ad> | <ad>", "Skill ekle / oluştur / göster", "Add / create / show a skill"),
    "brain": ("pull | status | search <sorgu>", "Beyin arşivlerini indir ve ara", "Download & search brain archives"),
    "train": ("", "Sıfırdan kendi modelini eğit (GGUF)", "Train your own model from scratch (GGUF)"),
    "test-model": ("[yol]", "Eğitilen GGUF modeli test et", "Test the trained GGUF model"),
    "upload": ("[yol]", "Dosyayı yükle ve mobile gönder", "Upload a file and send it to mobile"),
    "tasks": ("[rm <id>]", "Zamanlanmış görevler", "Scheduled tasks"),
    "schedule": ("<ne zaman> <ne>", "Görev zamanla (Zamancı)", "Schedule a task (Zamancı)"),
    "agents": ("<görev1> | <görev2> …", "Paralel alt ajanlar başlat", "Spawn parallel subagents"),
    "permissions": ("[ask|auto-edit|full-auto]", "İzin modu", "Permission mode"),
    "memory": ("[anahtar=değer]", "Hafızayı göster / kaydet", "Show / save memory"),
    "clear": ("", "Ekranı temizle", "Clear the screen"),
    "export": ("[dosya.md]", "Sohbeti Markdown olarak dışa aktar", "Export chat as Markdown"),
    "update": ("", "Güncellemeleri kontrol et", "Check for updates"),
    "doctor": ("", "Kurulum ve bağlantı teşhisi", "Diagnose install & connectivity"),
    "lang": ("[tr|en]", "Dil", "Language"),
    "egitim": ("", "Etkileşimli QJC eğitimi", "Interactive QJC tutorial"),
    "exit": ("", "Çık", "Quit"),
}


def brainkit_commands() -> List[str]:
    return [c for c in brain.command_names() if c not in BUILTIN]


def all_commands(lang: str = "tr") -> List[Tuple[str, str, str]]:
    """[(name, args, description)]"""
    out = [(n, a, tr if lang == "tr" else en) for n, (a, tr, en) in BUILTIN.items()]
    for c in brainkit_commands():
        desc = ("BrainKit: " + c) if lang != "tr" else ("BrainKit komutu: " + c)
        try:
            body = brain.command_doc(c)
            for ln in body.splitlines():
                s = ln.strip()
                if s and not s.startswith("#"):
                    desc = "BrainKit · " + s[:70]
                    break
        except Exception:
            pass
        out.append((c, "<istek>" if lang == "tr" else "<request>", desc))
    return out


def filter_commands(prefix: str, lang: str = "tr") -> List[Tuple[str, str, str]]:
    p = prefix.lstrip("/").lower()
    cmds = all_commands(lang)
    if not p:
        return cmds
    starts = [c for c in cmds if c[0].startswith(p)]
    contains = [c for c in cmds if p in c[0] and c not in starts]
    desc = [c for c in cmds if p in c[2].lower() and c not in starts and c not in contains]
    return starts + contains + desc

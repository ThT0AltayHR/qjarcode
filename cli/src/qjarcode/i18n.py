"""Turkish-first i18n (tr/en)."""
from __future__ import annotations

from typing import Dict

_LANG = "tr"

STRINGS: Dict[str, Dict[str, str]] = {
    "welcome": {"tr": "QJar~Coder'a hoş geldin", "en": "Welcome to QJar~Coder"},
    "welcome_name": {"tr": "Hoş geldin {name}! Ne inşa edelim?", "en": "Welcome {name}! What shall we build?"},
    "input_placeholder": {"tr": "Bir şey sor ya da / ile komut aç…", "en": "Ask anything or type / for commands…"},
    "thinking": {"tr": "Düşünüyorum…", "en": "Thinking…"},
    "offline": {"tr": "çevrimdışı", "en": "offline"},
    "online": {"tr": "çevrimiçi", "en": "online"},
    "not_signed_in": {"tr": "Giriş yapılmadı. /login, /signup veya /qr kullan.", "en": "Not signed in. Use /login, /signup or /qr."},
    "signed_in_as": {"tr": "{name} olarak giriş yapıldı.", "en": "Signed in as {name}."},
    "logout_ok": {"tr": "Çıkış yapıldı.", "en": "Signed out."},
    "perm_title": {"tr": "İzin gerekiyor", "en": "Permission required"},
    "perm_allow": {"tr": "İzin ver", "en": "Allow"},
    "perm_always": {"tr": "Bu oturumda hep izin ver", "en": "Always allow this session"},
    "perm_deny": {"tr": "Reddet", "en": "Deny"},
    "perm_denied": {"tr": "Kullanıcı izni reddetti.", "en": "User denied permission."},
    "schedule_done": {"tr": "Zamanlanmış görev ayarlandı", "en": "Scheduled task set"},
    "model_ready": {
        "tr": "Modelin {path} konumunda. Artık istediğin gibi kullanabilirsin.",
        "en": "Your model is at {path}. You can now use it however you like.",
    },
    "onb_title": {"tr": "Kurulum", "en": "Setup"},
    "onb_lang": {"tr": "Dil", "en": "Language"},
    "onb_name": {"tr": "Sana nasıl hitap edeyim?", "en": "What should I call you?"},
    "onb_theme": {"tr": "Tema", "en": "Theme"},
    "onb_account": {"tr": "Hesap", "en": "Account"},
    "onb_login": {"tr": "Giriş yap", "en": "Sign in"},
    "onb_signup": {"tr": "Kayıt ol", "en": "Sign up"},
    "onb_qr": {"tr": "QR ile giriş", "en": "Sign in with QR"},
    "onb_skip": {"tr": "Şimdilik geç", "en": "Skip for now"},
    "onb_perm": {"tr": "İzin modu", "en": "Permission mode"},
    "onb_finish": {"tr": "Başlayalım", "en": "Let's go"},
    "email": {"tr": "E-posta", "en": "Email"},
    "password": {"tr": "Şifre", "en": "Password"},
    "totp": {"tr": "2FA kodu (varsa)", "en": "2FA code (if enabled)"},
    "unknown_cmd": {"tr": "Bilinmeyen komut: {cmd}. /help yaz.", "en": "Unknown command: {cmd}. Type /help."},
    "cleared": {"tr": "Ekran temizlendi.", "en": "Screen cleared."},
    "new_chat": {"tr": "Yeni sohbet başlatıldı.", "en": "New chat started."},
    "theme_set": {"tr": "Tema: {theme}", "en": "Theme: {theme}"},
    "lang_set": {"tr": "Dil Türkçe olarak ayarlandı.", "en": "Language set to English."},
    "mem_saved": {"tr": "Hafızaya kaydedildi: {key}", "en": "Saved to memory: {key}"},
}


def set_lang(lang: str) -> None:
    global _LANG
    _LANG = "en" if str(lang).lower().startswith("en") else "tr"


def get_lang() -> str:
    return _LANG


def t(_key: str, **kw: object) -> str:
    entry = STRINGS.get(_key)
    if not entry:
        return _key
    s = entry.get(_LANG) or entry.get("tr") or _key
    try:
        return s.format(**kw)
    except Exception:
        return s

"""Where wu keeps its data. Secrets are encrypted with Windows DPAPI (tied to your Windows login)."""
import os, sys, json, ctypes
from ctypes import wintypes as wt
from pathlib import Path

APPDIR = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "wu"
SECRETS = APPDIR / "secrets.bin"
SETTINGS = APPDIR / "settings.json"
DB = APPDIR / "runs.db"


class _Blob(ctypes.Structure):
    _fields_ = [("cbData", wt.DWORD), ("pbData", ctypes.POINTER(ctypes.c_char))]


def _dpapi(data: bytes, encrypt: bool) -> bytes:
    if sys.platform != "win32":
        raise RuntimeError("wu stores credentials with Windows DPAPI and only runs on Windows.")
    crypt32, kernel32 = ctypes.windll.crypt32, ctypes.windll.kernel32
    kernel32.LocalFree.argtypes = [ctypes.c_void_p]
    buf = ctypes.create_string_buffer(data, len(data))
    inb = _Blob(len(data), ctypes.cast(buf, ctypes.POINTER(ctypes.c_char)))
    out = _Blob()
    if encrypt:
        ok = crypt32.CryptProtectData(ctypes.byref(inb), "wu", None, None, None, 0, ctypes.byref(out))
    else:
        ok = crypt32.CryptUnprotectData(ctypes.byref(inb), None, None, None, None, 0, ctypes.byref(out))
    if not ok:
        raise ctypes.WinError()
    try:
        return ctypes.string_at(out.pbData, out.cbData)
    finally:
        kernel32.LocalFree(ctypes.cast(out.pbData, ctypes.c_void_p))


def load_secrets() -> dict:
    try:
        return json.loads(_dpapi(SECRETS.read_bytes(), False).decode("utf-8"))
    except Exception:
        return {}


def save_secrets(d: dict) -> None:
    APPDIR.mkdir(parents=True, exist_ok=True)
    SECRETS.write_bytes(_dpapi(json.dumps(d).encode("utf-8"), True))


def load_settings() -> dict:
    try:
        return json.loads(SETTINGS.read_text(encoding="utf-8"))
    except Exception:
        return {}


def save_settings(d: dict) -> None:
    APPDIR.mkdir(parents=True, exist_ok=True)
    SETTINGS.write_text(json.dumps(d, indent=2), encoding="utf-8")


def is_configured() -> bool:
    s, sec = load_settings(), load_secrets()
    if not sec.get("openrouter_api_key") or s.get("storage") not in ("local", "neon"):
        return False
    return s["storage"] == "local" or bool(sec.get("neon_url"))

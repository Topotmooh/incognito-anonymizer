"""ЛАСТИК — точка входа EXE-сборки.

Платформа анонимизации документов и экспертизы.

Гарантии:
- данные пишутся в %LOCALAPPDATA%\\Lastik, а не в _MEIPASS (он временный);
- при первом запуске создаётся .env.server с случайным паролем admin;
- пароль выводится в консоль один раз и сохраняется в admin-password.txt;
- порт занят → понятное сообщение, а не traceback.
"""
from __future__ import annotations

import os
import secrets
import sys
import threading
import webbrowser
from pathlib import Path

HOST, PORT = "127.0.0.1", 8000
APP_NAME = "Lastik"
APP_TITLE = "ЛАСТИК — Платформа анонимизации документов и экспертизы"


def _root() -> Path:
    """Каталог рядом с EXE (frozen) или корень проекта (dev)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _data_dir() -> Path:
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get(
            "LOCALAPPDATA", str(Path.home() / "AppData" / "Local"))) / APP_NAME
    else:
        base = _root() / "server"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _setup_paths() -> Path:
    root = _root()
    for p in (root / "src", root):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))

    data = _data_dir()
    os.environ["ANONLEX_DATA_DIR"] = str(data)
    os.environ["ORG_DICT_PATH"] = str(data / "org_dict.json")
    os.environ["AUDIT_DB_PATH"] = str(data / "audit.db")
    os.environ["VAULT_KEY_PATH"] = str(data / "vault.key")

    from dotenv import load_dotenv
    env_file = data / ".env.server"
    if env_file.is_file():
        load_dotenv(env_file)
    else:
        dev_env = root / ".env.server"
        if dev_env.is_file():
            load_dotenv(dev_env)
    return data


def _ensure_credentials(data: Path) -> str | None:
    """Первый запуск: генерируем SECRET_KEY и пароль admin. Возвращает пароль."""
    import hashlib

    env_file = data / ".env.server"
    if env_file.is_file() and os.getenv("ADMIN_PASSWORD_HASH"):
        return None

    password = secrets.token_urlsafe(15)
    secret = secrets.token_hex(32)
    env_file.write_text(
        "SECRET_KEY=" + secret + "\n"
        "ADMIN_PASSWORD_HASH=" + hashlib.sha256(password.encode()).hexdigest() + "\n",
        encoding="utf-8",
    )
    os.environ["SECRET_KEY"] = secret
    os.environ["ADMIN_PASSWORD_HASH"] = hashlib.sha256(password.encode()).hexdigest()

    try:
        os.chmod(env_file, 0o600)
    except Exception:
        pass

    note = data / "admin-password.txt"
    note.write_text(
        "ЛАСТИК — учётная запись администратора\n"
        "Логин: admin\n"
        "Пароль: " + password + "\n\n"
        "Перенесите пароль в менеджер паролей и удалите этот файл.\n"
        "Сброс: Lastik.exe --reset-admin\n",
        encoding="utf-8",
    )
    return password


def _print_banner(data: Path, password: str | None) -> None:
    print("=" * 68)
    print("  " + APP_TITLE)
    print("=" * 68)
    print(f"  Адрес:     http://{HOST}:{PORT}")
    print(f"  Данные:    {data}")
    print(f"  Логин:     admin")
    if password:
        print(f"  Пароль:    {password}")
        print("  ⚠ Пароль показан ОДИН раз. Сохраните его в менеджер паролей.")
        print(f"  Копия:     {data / 'admin-password.txt'}  (удалите после переноса)")
    else:
        print("  Пароль:    задан ранее (сброс: --reset-admin)")
    print("-" * 68)
    print("  Остановка: Ctrl+C или закройте это окно")
    print("=" * 68)


def _selftest() -> int:
    import io
    from docx import Document
    from anonlex.pipeline import anonymize_docx

    doc = Document()
    doc.add_paragraph("Иванов Иван Иванович, ИНН 7707083893, ivanov@company.ru")
    buf = io.BytesIO()
    doc.save(buf)

    res = anonymize_docx(buf.getvalue())
    ok = res.spans >= 3 and "Иванов" not in res.preview
    print(f"[selftest] spans={res.spans} entities={len(res.mapping.entities)} ok={ok}")
    return 0 if ok else 1


def _port_busy() -> bool:
    import socket
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(0.4)
        return s.connect_ex((HOST, PORT)) == 0


def main() -> int:
    data = _setup_paths()

    if sys.platform == "win32":
        try:
            import ctypes
            ctypes.windll.kernel32.SetConsoleTitleW(APP_TITLE)
        except Exception:
            pass

    if "--selftest" in sys.argv:
        return _selftest()

    reset = "--reset-admin" in sys.argv
    if reset:
        env_file = data / ".env.server"
        if env_file.is_file():
            env_file.unlink()
        os.environ.pop("ADMIN_PASSWORD_HASH", None)

    password = _ensure_credentials(data)
    _print_banner(data, password)

    if _port_busy():
        print(f"\n❌ Порт {PORT} уже занят. Вероятно, ЛАСТИК уже запущен.")
        print(f"   Откройте http://{HOST}:{PORT} в браузере или закройте прежнее окно.")
        input("\nНажмите Enter для выхода...")
        return 1

    import uvicorn
    from server.main import app

    threading.Timer(1.5, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    try:
        uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
    except KeyboardInterrupt:
        print("\nОстановлено пользователем.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
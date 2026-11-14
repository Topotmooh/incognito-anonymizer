"""Точка входа EXE-сборки ЛАСТИК.
Платформа анонимизации документов и экспертизы ЛАСТИК.
"""
from __future__ import annotations

import os
import sys
import threading
import webbrowser
from pathlib import Path

HOST, PORT = "127.0.0.1", 8000


def _root() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent


def _data_dir() -> Path:
    """Данные пишем в %LOCALAPPDATA%\Lastik, а не в _MEIPASS."""
    if getattr(sys, "frozen", False):
        base = Path(os.environ.get("LOCALAPPDATA",
                 str(Path.home() / "AppData" / "Local"))) / "Lastik"
    else:
        base = _root() / "server"
    base.mkdir(parents=True, exist_ok=True)
    return base


def _setup_paths() -> None:
    root = _root()
    for p in (root / "src", root):
        if str(p) not in sys.path:
            sys.path.insert(0, str(p))
    data = _data_dir()
    os.environ.setdefault("ORG_DICT_PATH", str(data / "org_dict.json"))
    os.environ.setdefault("ANONLEX_DATA_DIR", str(data))


def _selftest() -> int:
    """Headless-проверка бандла: ядро работает без браузера."""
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


def main() -> int:
    _setup_paths()

    # Установить заголовок консоли
    if sys.platform == "win32":
        import ctypes
        ctypes.windll.kernel32.SetConsoleTitleW("ЛАСТИК — Анонимизация документов")

    if "--selftest" in sys.argv:
        return _selftest()

    import uvicorn
    from server.main import app

    threading.Timer(1.5, lambda: webbrowser.open(f"http://{HOST}:{PORT}")).start()
    uvicorn.run(app, host=HOST, port=PORT, log_level="warning")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
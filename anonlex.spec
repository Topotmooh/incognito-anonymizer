# -*- mode: python ; coding: utf-8 -*-
"""Сборка ЛАСТИК: FastAPI + ядро anonlex + фронтенд, формат onedir."""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(SPEC)), "src"))

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

hiddenimports = (
    collect_submodules("uvicorn")
    + collect_submodules("multipart")
    + collect_submodules("anonlex")
    + collect_submodules("server")
    + [
        "server.main", "server.auth", "server.audit", "server.errors",
        "server.roles", "server.vault", "server.cases",
        "anyio._backends._asyncio",
        "httptools", "websockets", "watchfiles",
        "docx", "fitz", "pymupdf", "openpyxl",
        "lxml", "lxml.etree", "lxml._elementpath",
        "PIL", "PIL.Image", "pytesseract",
        "cryptography", "cryptography.hazmat.primitives.ciphers.aead",
        "dotenv",
    ]
)

# ВАЖНО: назначение "static" — совпадает с BASE_DIR/"static" в frozen-режиме
datas = (
    collect_data_files("docx")
    + collect_data_files("openpyxl")
    + [("server/static", "static")]
)

# LASTIK: bundle portable Tesseract
if os.path.isdir("vendor/tesseract"):
    datas += [("vendor/tesseract", "tesseract")]
else:
    print("WARNING: vendor/tesseract missing")

a = Analysis(
    ["app_main.py"],
    pathex=["src", "."],
    binaries=[],
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=["tests", "pytest", "tkinter", "matplotlib", "numpy", "pandas",
              "IPython", "scipy", "easyocr", "torch"],
    noarchive=False,
)

pyz = PYZ(a.pure, a.zipped_data)

exe = EXE(
    pyz, a.scripts, [],
    exclude_binaries=True,
    name="Lastik",
    debug=False,
    strip=False,
    upx=False,
    console=True,          # консоль нужна: там пароль первого запуска и логи
    icon=None,             # подставьте "docs/lastik.ico" при наличии
)

coll = COLLECT(
    exe, a.binaries, a.zipfiles, a.datas,
    strip=False,
    upx=False,
    name="Lastik",
)
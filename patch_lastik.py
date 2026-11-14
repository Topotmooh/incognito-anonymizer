# -*- coding: utf-8 -*-
# LASTIK: portable Tesseract + raw docstring + spec/iss patches. Idempotent.
import pathlib

R = pathlib.Path(".")
report = []

p = R / "src/anonlex/knowledge.py"
s = p.read_text(encoding="utf-8")
if s.startswith('"""'):
    p.write_text("r" + s, encoding="utf-8")
    report.append("knowledge.py: docstring -> raw")
else:
    report.append("knowledge.py: skip (already raw)")

p = R / "src/anonlex/pdf_anonymizer.py"
s = p.read_text(encoding="utf-8")
MARK = "LASTIK_PORTABLE_TESSERACT"
if MARK in s:
    report.append("pdf_anonymizer.py: skip (patched)")
else:
    block = """

# === LASTIK_PORTABLE_TESSERACT: portable copy has priority ===
def _find_tesseract():
    import os as _os, shutil as _sh, sys as _sys
    from pathlib import Path as _P
    c = []
    if getattr(_sys, "frozen", False):
        c.append(_P(_sys._MEIPASS) / "tesseract" / "tesseract.exe")
        c.append(_P(_sys.executable).parent / "tesseract" / "tesseract.exe")
    c.append(_P(__file__).resolve().parents[2] / "vendor" / "tesseract" / "tesseract.exe")
    c += [
        _P(r"C:\\Program Files\\Tesseract-OCR\\tesseract.exe"),
        _P(r"C:\\Program Files (x86)\\Tesseract-OCR\\tesseract.exe"),
        _P(_os.environ.get("LOCALAPPDATA", "")) / "Programs" / "Tesseract-OCR" / "tesseract.exe",
    ]
    for x in c:
        try:
            if x.is_file():
                return str(x)
        except Exception:
            pass
    return _sh.which("tesseract")


TESSERACT_CMD = _find_tesseract()
if TESSERACT_CMD:
    try:
        import os as _os
        from pathlib import Path as _P
        pytesseract.pytesseract.tesseract_cmd = TESSERACT_CMD
        _td = _P(TESSERACT_CMD).parent / "tessdata"
        if _td.is_dir():
            _os.environ["TESSDATA_PREFIX"] = str(_td)
        PROCESS_LOG.append("Tesseract (portable-first): " + TESSERACT_CMD)
    except Exception:
        pass
"""
    p.write_text(s.rstrip() + block, encoding="utf-8")
    report.append("pdf_anonymizer.py: portable-first resolver appended")

p = R / "anonlex.spec"
s = p.read_text(encoding="utf-8")
if "vendor/tesseract" in s:
    report.append("anonlex.spec: skip (patched)")
elif "a = Analysis(" in s:
    ins = ("# LASTIK: bundle portable Tesseract\n"
           "if os.path.isdir(\"vendor/tesseract\"):\n"
           "    datas += [(\"vendor/tesseract\", \"tesseract\")]\n"
           "else:\n"
           "    print(\"WARNING: vendor/tesseract missing\")\n\n")
    s = s.replace("a = Analysis(", ins + "a = Analysis(", 1)
    p.write_text(s, encoding="utf-8")
    report.append("anonlex.spec: vendor/tesseract added to datas")
else:
    report.append("anonlex.spec: MANUAL FIX NEEDED (no 'a = Analysis(')")

p = R / "lastik-installer.iss"
if p.is_file():
    s = p.read_text(encoding="utf-8-sig")
    code = """[Code]
function TesseractBundled(): Boolean;
begin
  Result := FileExists(ExpandConstant('{app}\\_internal\\tesseract\\tesseract.exe'));
end;

procedure CurStepChanged(CurStep: TSetupStep);
var
  Msg: String;
begin
  if CurStep = ssPostInstall then
  begin
    Msg := 'Установка завершена.' + #13#10 + #13#10 +
           'При первом запуске откроется консоль с ОДНОРАЗОВЫМ паролем admin.' + #13#10 +
           'Сохраните его в менеджер паролей.' + #13#10 + #13#10 +
           'Данные и журнал аудита: %LOCALAPPDATA%\\Lastik' + #13#10 +
           'Сброс пароля: Lastik.exe --reset-admin' + #13#10 + #13#10;
    if TesseractBundled() then
      Msg := Msg + 'OCR для скан-PDF входит в комплект. Ничего докачивать не нужно.'
    else
      Msg := Msg + 'ВНИМАНИЕ: OCR-модуль не вложен в эту сборку.';
    MsgBox(Msg, mbInformation, MB_OK);
  end;
end;
"""
    i = s.find("[Code]")
    s = (s[:i] if i >= 0 else s.rstrip() + "\n\n") + code
    p.write_text(s, encoding="utf-8")
    report.append("lastik-installer.iss: [Code] updated")
else:
    report.append("lastik-installer.iss: not found, skip")

print("\n".join("  " + r for r in report))

v = R / "vendor/tesseract"
if v.is_dir():
    allf = [f for f in v.rglob("*") if f.is_file()]
    total = sum(f.stat().st_size for f in allf) / 1048576
    print("\nvendor/tesseract = %.1f MB. Top-12:" % total)
    for f in sorted(allf, key=lambda f: -f.stat().st_size)[:12]:
        print("  %7.1f MB  %s" % (f.stat().st_size / 1048576, f.relative_to(v)))

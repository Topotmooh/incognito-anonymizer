"""Сборка синтетического корпуса: samples/corpus/contract-NNN.docx + .gold.json."""

from __future__ import annotations

import io
import json
import pathlib
import random
import zipfile

from anonlex.corpus import build_document

W_DECL = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'


def make_docx(paragraphs: list) -> bytes:
    body = "".join(
        "<w:p>"
        + "".join(f'<w:r><w:t xml:space="preserve">{run}</w:t></w:r>' for run in runs)
        + "</w:p>"
        for runs in paragraphs
    )
    document = (
        '<?xml version="1.0" encoding="UTF-8" standalone="yes"?>\r\n'
        f"<w:document {W_DECL}><w:body>{body}</w:body></w:document>"
    )
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("[Content_Types].xml", b"<Types/>")
        zf.writestr("word/document.xml", document.encode("utf-8"))
    return buf.getvalue()


def main(count: int = 10, seed: int = 42) -> int:
    rng = random.Random(seed)
    out_dir = pathlib.Path(__file__).resolve().parents[1] / "samples" / "corpus"
    out_dir.mkdir(parents=True, exist_ok=True)
    for index in range(1, count + 1):
        paragraphs, gold = build_document(rng, index)
        (out_dir / f"contract-{index:03d}.docx").write_bytes(make_docx(paragraphs))
        (out_dir / f"contract-{index:03d}.gold.json").write_text(
            json.dumps(gold, ensure_ascii=False, indent=2), encoding="utf-8"
        )
    print(f"Корпус собран: {count} документов в {out_dir}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
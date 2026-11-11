import io, zipfile
from anonlex.pipeline import anonymize_docx

W = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
paras = [
    "Иванов Иван Иванович подписал договор.",
    "Иванова Ивана Ивановича уведомить письменно.",
    "Иванов И.И.作为 генерального директора.",
    "ООО Ромашка ИНН 7812543854",
    "Паспорт 45 00 123456 выдан 01.01.2015.",
]
body = "".join("<w:p><w:r><w:t>%s</w:t></w:r></w:p>" % p for p in paras)
xml = '<?xml version="1.0" encoding="UTF-8"?><w:document xmlns:w="%s"><w:body>%s</w:body></w:document>' % (W, body)

buf = io.BytesIO()
with zipfile.ZipFile(buf, "w") as z:
    z.writestr("[Content_Types].xml",
               '<?xml version="1.0"?><Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types"/>')
    z.writestr("word/document.xml", xml)

res = anonymize_docx(buf.getvalue())
with zipfile.ZipFile(io.BytesIO(res.docx)) as z:
    doc = z.read("word/document.xml").decode("utf8")

print("--- RESULT TEXT ---")
print(doc)
print("--- ENTITIES IN MAPPING ---")
for e in res.mapping.entities:
    print(e.category, "|", e.original_value, "->", e.placeholder)
print("--- LEAK CHECK ---")
for frag in ["Иванов", "Иванова", "Иванович", "Ромашка", "7812543854", "45 00 123456"]:
    print(("LEAK  " if frag in doc else "clean ") + frag)

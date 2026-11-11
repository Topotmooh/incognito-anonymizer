p = r'd:\projects\anonlex\src\anonlex\finder.py'
c = open(p, 'r', encoding='utf-8').read()

left = "(?<![А-Яа-яA-Za-z0-9_])"
right = "(?![А-Яа-яA-Za-z0-9_])"
bs = chr(8)  # backspace character that replaced \b in the file

# Replace \x08 at start of pattern with left boundary, add right boundary before closing
c = c.replace(
    '_SWIFT_LABELS_RE = re.compile(r"' + bs + r'SWIFT[:\\\\s]", re.IGNORECASE)',
    '_SWIFT_LABELS_RE = re.compile(r"' + left + r'SWIFT[:\\\\s]' + right + '", re.IGNORECASE)'
)
c = c.replace(
    '_IBAN_LABELS_RE = re.compile(r"' + bs + r'IBAN[:\\\\s]", re.IGNORECASE)',
    '_IBAN_LABELS_RE = re.compile(r"' + left + r'IBAN[:\\\\s]' + right + '", re.IGNORECASE)'
)
c = c.replace(
    '_TAXID_LABELS_RE = re.compile(r"' + bs + r'(?:TAX\\\\s*ID|Налоговый\\\\s+ID|ИНН\\\\s+нерезидента)[:\\\\s]", re.IGNORECASE)',
    '_TAXID_LABELS_RE = re.compile(r"' + left + r'(?:TAX\\\\s*ID|Налоговый\\\\s+ID|ИНН\\\\s+нерезидента)[:\\\\s]' + right + '", re.IGNORECASE)'
)
c = c.replace(
    '_CONTRACT_LABELS_RE = re.compile(r"' + bs + r'(?:договор|контракт|соглашение|№\\\\s*договора)[:\\\\s№]", re.IGNORECASE)',
    '_CONTRACT_LABELS_RE = re.compile(r"' + left + r'(?:договор|контракт|соглашение|№\\\\s*договора)[:\\\\s№]' + right + '", re.IGNORECASE)'
)

open(p, 'w', encoding='utf-8').write(c)
print('Label regexes fixed')
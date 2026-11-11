p = r'd:\projects\anonlex\src\anonlex\finder.py'
c = open(p, 'r', encoding='utf-8').read()
bs = chr(8)
L = '(?<![А-Яа-яA-Za-z0-9_])'
R = '(?![А-Яа-яA-Za-z0-9_])'
c = c.replace(bs + 'SWIFT[:\\s]"', L + 'SWIFT[:\\s]' + R + '"')
c = c.replace(bs + 'IBAN[:\\s]"', L + 'IBAN[:\\s]' + R + '"')
c = c.replace(bs + '(?:TAX\\s*ID|Налоговый\\s+ID|ИНН\\s+нерезидента)[:\\s]"', L + '(?:TAX\\s*ID|Налоговый\\s+ID|ИНН\\s+нерезидента)[:\\s]' + R + '"')
c = c.replace(bs + '(?:договор|контракт|соглашение|№\\s*договора)[:\\s№]"', L + '(?:договор|контракт|соглашение|№\\s*договора)[:\\s№]' + R + '"')
open(p, 'w', encoding='utf-8').write(c)
print('Done')
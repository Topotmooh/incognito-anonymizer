p = r'd:\projects\anonlex\src\anonlex\finder.py'
c = open(p, 'r', encoding='utf-8').read()
bs = chr(8)
left = '(?<![А-Яа-яA-Za-z0-9_])'
right = '(?![А-Яа-яA-Za-z0-9_])'
lines = c.split(chr(10))
fixed = 0
for i, line in enumerate(lines):
    if bs in line and 'LABELS_RE' in line:
        idx = line.find(bs)
        line = line[:idx] + left + line[idx+1:]

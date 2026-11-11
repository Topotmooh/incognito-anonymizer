from pathlib import Path
p = Path(r'd:\projects\anonlex\src\anonlex\finder.py')
bs = chr(92)
c = p.read_text(encoding='utf-8')
lines = c.split(chr(10))
lines[46] = '_URL_RE = re.compile(r'https?://[^' + bs + 's<>{}|' + bs*2 + chr(94) + chr(96) + bs*2 + '[' + bs*2 + ']' + bs*2 + ']]+')'
c = chr(10).join(lines)
p.write_text(c, encoding='utf-8')
print('Line 47 fixed')

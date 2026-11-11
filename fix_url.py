from pathlib import Path
p = Path(r'd:\projects\anonlex\src\anonlex\finder.py')
bs = chr(92)
c = p.read_text(encoding='utf-8')
lines = c.split(chr(10))
c = chr(10).join(lines)
p.write_text(c, encoding='utf-8')
print('Done')

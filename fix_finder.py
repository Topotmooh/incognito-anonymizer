#!/usr/bin/env python3
"""Fix finder.py regex boundaries and add PERSON/COMPANY patterns."""

from pathlib import Path

path = Path(r"d:\projects\anonlex\src\anonlex\finder.py")
content = path.read_text(encoding="utf-8")

# 1. Fix _URL_RE syntax error
old_url = r'_URL_RE = re.compile(r"https?://[^\s<>\"{}|\\^`\\[\]]+")'
new_url = r"_URL_RE = re.compile(r'https?://[^\s<>{}|\\^`\[\]]+')"
assert old_url in content, f"URL_RE pattern not found"
content = content.replace(old_url, new_url)

# 2. Replace all weak boundaries with strict Cyrillic-aware boundaries
content = content.replace(r"(?<![A-Za-z0-9])", r"(?<![А-Яа-яA-Za-z0-9_])")
content = content.replace(r"(?![A-Za-z0-9])", r"(?![А-Яа-яA-Za-z0-9_])")

path.write_text(content, encoding="utf-8")
print("Step 1-2 done: boundaries fixed")
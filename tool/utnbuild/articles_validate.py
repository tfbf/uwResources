"""Guardrails for the tA/tW article books.
  QA1 every article in the registry appears exactly once (by its \\zid), active or retired
  QA2 every link-href points to an existing chapter (same project or prj:en_uta / prj:en_utw via the registry)
  QA3 article wording unchanged: Markdown -> plain text vs USFM -> plain text (independent paths, documented transforms)
  Q5-Q7 per line, as for en_utn, plus: no stray backslash, no Markdown table pipe outside \\jmp attributes"""
import re, unicodedata
from .validate import check_lines

LEFTOVERS_ART = ['**', '[[', ']]', 'rc://', '](', '<br', '<sup', '</', '<u>', '\\n']

def _plain_usfm(lines):
    s = '\n'.join(lines)
    s = s.replace('\u02BC', '\u2019')
    s = re.sub(r'\|link-href="[^"]*"', '', s)
    s = re.sub(r'\\zid [^\\]*\\zid\*', '', s)
    s = re.sub(r'(?m)^\\li\d \d+\. ', ' ', s)                        # renumbered list numbers
    s = re.sub(r'(?m)^\\[a-z]+\d* ?', ' ', s)                        # paragraph markers
    s = re.sub(r'\\\+?[a-z]+\d*\*', '', s)                            # closing character markers: no space
    s = re.sub(r'\\\+?[a-z]+\d* ', '', s)                             # opening character markers (+ their space)
    s = s.replace('＼', '\\')                                     # A5, after markers are gone
    return _norm(s)

def _plain_md(md, titles, link_text=None):
    s = unicodedata.normalize('NFC', md.replace('\r\n', '\n'))       # output is NFC (Q7); source may not be
    s = re.sub(r'<br\s*/?>', ' ', s)
    s = re.sub(r'\\\[\^(\d+)\\\]', r'[\1]', s)
    s = re.sub(r'\\([\[\]_*()#|])', lambda m: {'[': '\uE000', ']': '\uE001'}.get(m.group(1), m.group(1)), s)
    s = re.sub(r'\[\[(rc://[^\]]+)\]\]', lambda m: titles(m.group(1)) or m.group(0), s)
    s = re.sub(r'!\[([^\]]*)\]\(([^)]*)\)', r'Image: \1 (\2)', s)
    s = re.sub(r'\[([^\[\]]+)\]\((https?://[^)]+)\)', r'\1 (\2)', s)
    s = re.sub(r'\[([^\[\]]+)\]\(([^)]+)\)', lambda m: link_text(m.group(1), m.group(2)) if link_text else m.group(1), s)
    s = re.sub(r'<([^<>\s]+@[^<>\s]+|https?://[^<>\s]+)>', r'\1', s)
    s = re.sub(r'</?(sup|u)>', '', s)
    s = re.sub(r'(?m)^\s*([*+-]|\d+\.)\s+', ' ', s)                  # list markers (before headings: "### 1. Overview")
    s = re.sub(r'(?m)^\s*#{1,6}\s+', ' ', s)
    s = re.sub(r'(?m)^\s*(>\s*)+', ' ', s)
    s = re.sub(r'(?m)^\s*\|?\s*:?-{2,}[-:|\s]*$', ' ', s)            # table separator rows
    s = re.sub(r':?-{3,}:?', ' ', s)                                 # separators inside flattened tables
    s = re.sub(r'(?m)^\s*\|.*$', lambda m: m.group(0).replace('|', ' '), s)   # pipes are table syntax only on table lines
    s = s.replace('\uE000', '[').replace('\uE001', ']')
    return _norm(s)

def _norm(s):
    s = s.replace('*', '').replace('_', '')                          # emphasis markers may sit inside words (**un**happy)
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'\s+([,.;:!?’”)\]])', r'\1', s)
    s = re.sub(r'([(\[“‘])\s+', r'\1', s)
    return s

def validate(books, arts, registry, coll, known, project_of, rc_title, link_text_for=None):
    """books: {book: usfm}; project_of: {'ta': 'en_uta', 'tw': 'en_utw'}; rc_title(link) -> title;
    link_text_for(article) -> fn(text, target) giving the displayed link text (transform A9)"""
    fail, warn = [], []
    chapters = {}                                                   # book -> set(chapter)
    zids, blocks = {}, {}
    for book, usfm in books.items():
        fail += check_lines(f'{project_of[coll]} {book}', usfm, known, leftovers=LEFTOVERS_ART, extra_chars={'\uFF3C'})
        for i, line in enumerate(usfm.split('\n'), 1):
            if re.search(r'\\(?![+a-z])', line): fail.append(f'Q6 {book} line {i}: stray backslash')
            rest = re.sub(r'^\\[a-z]+\d? \\v \d+ ', '', line)          # "\p \v 1 …" is the one allowed place for \v
            if re.search(r'.\\c \d', line) or re.search(r'\\v \d', rest):
                fail.append(f'Q5 {book} line {i}: \\c or \\v inside a line (literal USFM sample?)')
            text = re.sub(r'\|link-(href|title)="[^"]*"', '', line)
            if re.match(r'\\[a-z]+\d? \|', text) or re.search(r'\|\s*$', text):
                fail.append(f'Q6 {book} line {i}: unconverted table row')
        chapters[book] = set()
        cur = None
        for line in usfm.split('\n'):
            m = re.match(r'\\c (\d+)$', line)
            if m: chapters[book].add(int(m.group(1))); cur = None; continue
            m = re.search(r'\\zid ([^\\]+)\\zid\*', line)
            if m:
                k = m.group(1)
                if k in zids: fail.append(f'QA1 {k} appears twice')
                zids[k] = book; cur = k; blocks[k] = []; continue
            if cur: blocks[cur].append(line)
    expected = {f'{c}:{k}' for (c, k) in registry if c == coll}
    for k in sorted(expected - set(zids)): fail.append(f'QA1 missing article {k}')
    for k in sorted(set(zids) - expected): fail.append(f'QA1 unexpected article {k}')

    # QA2 links
    other = {(r['book'], int(r['chapter'])): r for (c, _), r in registry.items()}
    for book, usfm in books.items():
        for href in re.findall(r'link-href="([^"]*)"', usfm):
            m = re.fullmatch(r'(?:prj:(\S+) )?(XX[A-G]) (\d+):1', href)
            if not m: fail.append(f'QA2 {book}: malformed link {href}'); continue
            proj, b, ch = m.group(1), m.group(2), int(m.group(3))
            if proj is None or proj == project_of[coll]:
                if ch not in chapters.get(b, set()): fail.append(f'QA2 {book}: link to missing chapter {b} {ch}')
            else:
                tcoll = {v: k for k, v in project_of.items()}.get(proj)
                ok = any(c == tcoll and r['book'] == b and int(r['chapter']) == ch and r['status'] == 'active'
                         for (c, _), r in registry.items())
                if not ok: fail.append(f'QA2 {book}: link {href} has no active article')

    # QA3 wording
    for a in arts:
        k = f'{coll}:{a.key}'
        if k not in blocks: continue
        body = [l for l in blocks[k] if not l.startswith('\\p \\v 1') and not re.match(
            r'\\p \\it (In order to understand this topic|Next we recommend you learn about)', l)]
        u, s = _plain_usfm(body), _plain_md(a.body, rc_title, link_text_for(a) if link_text_for else None)
        if u != s:
            j = next((i for i in range(min(len(u), len(s))) if u[i] != s[i]), min(len(u), len(s)))
            fail.append(f'QA3 {k}: text differs at {j}: usfm …{u[max(0, j - 40):j + 40]!r} vs md …{s[max(0, j - 40):j + 40]!r}')
    return fail, warn

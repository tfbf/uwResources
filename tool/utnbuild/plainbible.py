"""ULT / UST aligned USFM -> plain Paratext USFM (en_ult, ust).

strip(text, book, id_line) removes the word-alignment layer only:
  \\zaln-s |…\\*  \\zaln-e\\*     milestones          -> removed
  \\w word|x-…\\w*               word wrappers       -> word
  \\ts\\*                        chunk markers       -> removed
and re-lays the text out one paragraph marker / verse per line. Everything else (headings, footnotes,
Psalm titles, poetry, {supplied words}, punctuation) is kept. The only change to the words themselves
is APOS-1 (word-medial ’ -> ʼ, rules/apostrophes.toml), applied by the caller.

check(src, out, book) are the guardrails (independent of strip):
  B1  the text is unchanged: both sides reduced to plain text with whitespace collapsed must be equal
      (apostrophe ʼ counted as ’)
  B2  same chapters and verses as the source
  B3  no alignment leftovers (\\w, \\zaln, x-occurrence, \\ts, |)
  B4  character markers balanced (\\f, \\qs, \\bk, \\em, \\fq/\\fqa when closed)
"""
import re

ID_RE = re.compile(r'^\\id [^\n]*', re.M)
ZALN = re.compile(r'\\zaln-s\s*\|[^\\]*\\\*|\\zaln-e\\\*')
WORD = re.compile(r'\\w ([^|\\]*)(?:\|[^\\]*)?\\w\*')
TS = re.compile(r'\\ts\\\*')
# markers that start a new line in Paratext's layout (paragraphs, headings, chapter, verse)
PARA = re.compile(r'\s*(\\(?:id|usfm|ide|h|toc\d|mt\d?|imt\d?|ip|im|is\d?|c|cl|p|m|mi|q\d?|qm\d?|qa|pi\d?|pm|pmc|pmo|pmr|'
                  r'b|d|ms\d?|s\d?|r|sr|sp|li\d?|nb)(?=[ \n]|$))')

def strip(text, id_line):
    t = text.replace('\r\n', '\n')
    t = ID_RE.sub(lambda m: id_line, t, count=1)
    t = ZALN.sub('', t)
    t = WORD.sub(lambda m: m.group(1), t)
    t = TS.sub('', t)
    t = re.sub(r'\s+', ' ', t).strip()
    t = PARA.sub(lambda m: '\n' + m.group(1), t)
    t = re.sub(r'\\v (\d+(?:-\d+)?) ?', lambda m: '\n\\v ' + m.group(1) + ' ', t)     # each verse on its own line
    t = re.sub(r'[ ]+\n', '\n', t)
    t = re.sub(r' +(\\\+?[a-z]+\d*\*)(?=\s|$)', r'\1', t)         # 'Selah \qs*' -> 'Selah\qs*'
    return t.strip('\n') + '\n'

# ---------------------------------------------------------------- guardrails (separate path)

def _plain(s, source):
    s = s.replace('\r\n', '\n').replace('ʼ', '’')
    s = re.sub(r'(?m)^\\id .*$', '', s)
    if source:
        s = re.sub(r'\\zaln-[se][^\\]*?\\\*', '', s)           # milestone (attributes have no backslash)
        s = re.sub(r'\|[^\\]*(?=\\w\*)', '', s)               # \w attributes
        s = s.replace('\\ts\\*', '')
    s = re.sub(r'\\\+?[a-z0-9]+\*', '', s)                      # closing markers: nothing
    s = re.sub(r'\\\+?[a-z0-9]+ ?', '', s)                      # opening markers + the one space that belongs to them
    return re.sub(r'\s+', ' ', s).strip()

def _verses(s):
    out, ch = [], 0
    for m in re.finditer(r'\\c (\d+)|\\v (\d+(?:-\d+)?)', s):
        if m.group(1): ch = int(m.group(1))
        else: out.append((ch, m.group(2)))
    return out

def check(src, out, book):
    fail = []
    a, b = _plain(src, True), _plain(out, False)
    if a != b:
        i = next((k for k in range(min(len(a), len(b))) if a[k] != b[k]), min(len(a), len(b)))
        fail.append(f'B1 {book}: text differs from the source at char {i}: source …{a[max(0, i-40):i+40]!r} '
                    f'vs output …{b[max(0, i-40):i+40]!r}')
    if _verses(src) != _verses(out): fail.append(f'B2 {book}: chapters/verses differ from the source')
    for i, line in enumerate(out.split('\n'), 1):
        for bad in ('\\w ', '\\w*', '\\zaln', 'x-occurrence', 'x-strong', '\\ts', '|'):
            if bad in line: fail.append(f'B3 {book} line {i}: leftover {bad!r}'); break
        for cm in ('f', 'qs', 'bk', 'em', 'x'):
            o = len(re.findall(r'\\%s ' % cm, line)); c = len(re.findall(r'\\%s\*' % cm, line))
            if o != c: fail.append(f'B4 {book} line {i}: unbalanced \\{cm} ({o} open, {c} close)')
    return fail

def space_before_punct(out):
    """warning: ' ,' etc. created by the re-layout (not in the source text)"""
    return [m.group(0) for m in re.finditer(r'\S{0,15} [,.;:!?)\]”’][^\n]{0,15}', out)]

"""Reading USFM Bibles: original-language texts (UGNT/UHB) and word-aligned English (ULT/UST).

Alignment model (unfoldingWord USFM 3 alignment):
  \\zaln-s |x-content="Θεοῦ" x-occurrence="2" ...\\* \\w of|...\\w* \\w God|...\\w* \\zaln-e\\*
Each English word belongs to every alignment span that is open around it. Spans can nest
(several original words aligned as a group to the same English words)."""
import re, unicodedata

WORD_JOINER = '\u2060'
# separators used to split/compare original-language words (keep ’ elision mark inside Greek words)
_SEP = re.compile(r'[\s,.;:·;!?“”"()\[\]—–\-׃־׀\u2060…]+')
# separators between quote words: spaces, maqaf, and punctuation glued between two words in a tN quote
# ("Θεοῦ.καθὼς" MRK 1:1-4, "βασίλισσα…" REV 18:7)
QUOTE_SPLIT = re.compile(r'[\s־.…]+')

def nfc(s):
    return unicodedata.normalize('NFC', s)

def norm(w):
    """comparison key for an original-language word (quote vs text vs x-content)"""
    return _SEP.sub('', nfc(w).replace("'", '’'))

def display_orig(w):
    """original-language word as displayed in Paratext: drop the invisible morpheme separator U+2060
    (en_utn does not allow invisible characters)."""
    return nfc(w.replace(WORD_JOINER, ''))

def split_verses(text):
    """{(chapter, verse): raw USFM of that verse}. Verse bridges are keyed on their first verse
    and also recorded in .bridges. Words between \\c and the first \\v (a Psalm title in \\d) are verse 0,
    which is where tN puts its "c:front" notes."""
    out, bridges = {}, {}
    ch = vs = None
    for part in re.split(r'(\\c \d+|\\v \d+(?:-\d+)?)', text):
        mc = re.fullmatch(r'\\c (\d+)', part)
        mv = re.fullmatch(r'\\v (\d+)(?:-(\d+))?', part)
        if mc:
            ch, vs = int(mc.group(1)), None
        elif mv:
            vs = int(mv.group(1)); out[(ch, vs)] = ''
            if mv.group(2): bridges[(ch, vs)] = int(mv.group(2))
        elif ch is not None and vs is not None:
            out[(ch, vs)] += part
        elif ch is not None and '\\w ' in part:
            title = part[part.index('\\d'):] if '\\d' in part else part   # drop a section heading (\ms1 Book Two)
            out[(ch, 0)] = re.sub(r'\\va \d+\\va\*', '', title)       # title; UHB carries the Hebrew number in \va
    return out, bridges

def header(text):
    h = {}
    for m in re.finditer(r'(?m)^\\(h|toc1|toc2|toc3) (.+)$', text):
        h[m.group(1)] = m.group(2).strip()
    return h

def orig_words(vtext):
    return [nfc(m.group(1)) for m in re.finditer(r'\\w ([^|\\]+)\|', vtext)]

_ALIGN_TOKENS = re.compile(r'\\zaln-s \|([^\\]*)\\\*|\\zaln-e\\\*|\\w ([^|\\]+)\|[^\\]*\\w\*')
_ZALN = re.compile(r'\\zaln-s [^\\]*\\\*|\\zaln-e\\\*')

class Aligned:
    """English words of one or more verses, plus key (verse, orig word, occurrence) -> English positions."""
    def __init__(self):
        self.eng, self.amap, self.join, self.verse_start = [], {}, {}, {}
        self.after, self._tail, self.inside, self._depth = {}, '', {}, 0

    def add_verse(self, v, vtext):
        self.verse_start[v] = len(self.eng)
        stack, last_end = [], 0
        # text before the first word continues the previous verse's tail (verse-range notes)
        carry = self._tail if self.eng else ''
        for m in _ALIGN_TOKENS.finditer(vtext):
            if m.group(1) is not None:
                a = m.group(1)
                c = re.search(r'x-content="([^"]*)"', a); o = re.search(r'x-occurrence="(\d+)"', a)
                key = (v, norm(c.group(1)), int(o.group(1)))
                stack.append(key); self.amap.setdefault(key, [])
            elif m.group(2) is not None:
                # keep the ULT's own text between two consecutive words: punctuation (", ‘"),
                # braces around supplied words ("Cretans {are} always"), hyphens ("non-lying")
                gap = _clean_between(carry + vtext[last_end:m.start()]); carry = ''
                pos = len(self.eng)
                self.join[pos] = gap
                self._depth = max(0, self._depth + gap.count('{') - gap.count('}'))
                self.inside[pos] = self._depth > 0          # word supplied by the ULT: shown in {braces}
                if pos - 1 >= 0: self.after[pos - 1] = gap
                self.eng.append(m.group(2)); last_end = m.end()
                for k in stack: self.amap[k].append(pos)
            else:
                if stack: stack.pop()
        self._tail = vtext[last_end:] if self.eng else ''
        if self.eng: self.after[len(self.eng) - 1] = _clean_between(self._tail)
        return self

    def text(self, positions):
        """English words at these positions in English order, with the ULT's own punctuation and
        {braces} between consecutive words; '…' marks gaps; '—' if none."""
        ps = sorted(set(positions))
        if not ps: return '—'
        segs, cur = [], [ps[0]]
        for a, b in zip(ps, ps[1:]):
            if b == a + 1: cur.append(b)
            else: segs.append(cur); cur = [b]
        segs.append(cur)
        parts = []
        for seg in segs:
            s = self.eng[seg[0]] + ''.join(self.join.get(p, ' ') + self.eng[p] for p in seg[1:])
            # a segment may start or end inside a supplied-word span "{…}": add that brace
            if self.inside.get(seg[0]): s = '{' + s
            if self.inside.get(seg[-1]): s = s + '}'
            parts.append(s)
        return ' … '.join(parts)

def _clean_between(s):
    s = _ZALN.sub('', s)
    s = re.sub(r'\\f .*?\\f\*|\\x .*?\\x\*', '', s, flags=re.S)
    s = re.sub(r'\\ts\\\*', ' ', s)                           # chunk marker "\ts\*" between verses
    s = re.sub(r'\\[a-z0-9]+\*?', ' ', s)
    return re.sub(r'\s+', ' ', s)

def plain_verse(vtext):
    """readable verse text from aligned USFM (markers removed, footnotes dropped)"""
    t = _ZALN.sub('', vtext)
    t = re.sub(r'\\w ([^|\\]*)\|[^\\]*\\w\*', r'\1', t)
    t = re.sub(r'\\f .*?\\f\*', '', t, flags=re.S)
    t = re.sub(r'\\x .*?\\x\*', '', t, flags=re.S)
    t = re.sub(r'\\ts\\\*', ' ', t)
    t = re.sub(r'\\(?:pmo|pmc|pmr|pm|pi\d?|pc|p|mi|m|q\d?|qs\*?|qa|b|s5|d|nb|li\d?|cls|sp)(?![a-z0-9])\*?', ' ', t)
    t = re.sub(r'\\(?:add|nd|wj|qs|tl|bk|k|it|bd|em|sc)\*?', '', t)
    t = re.sub(r'\s+', ' ', t).strip()
    t = re.sub(r'\s+([,.;:!?’”)])', r'\1', t)
    if '\\' in t:
        raise ValueError('unhandled USFM in verse text: ' + t[:120])
    return nfc(t)

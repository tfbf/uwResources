"""Translation Notes TSV rows and Markdown -> USFM conversion.

Documented transforms (guardrail Q3 checks that nothing else changes in the text):
  T1  **x**                         -> \\zbd x\\zbd*   (custom bold style, not checked as project-language text)
  T2  [x] (alternate translation)   -> “x”
  T3  [text](../03/15.md)           -> text            (internal tN link; link target dropped)
  T4  [[rc://*/ta/man/translate/s]] -> \\jmp <tA title>\\jmp*  (link-href to come when tA is in Paratext)
      [[rc://*/tw/dict/bible/k/s]]  -> \\jmp <tW title>\\jmp*
  T5  SupportReference              -> "(See: <tA title>)" appended to the explanation
  T6  \\n (literal, in TSV)         -> paragraph/line break
  T7  "Alternate translation: …"    -> separate row when it occurs exactly once in a note
"""
import os, re
from dataclasses import dataclass, field

@dataclass
class Note:
    book: str
    ref: str          # as in TSV: "front:intro", "1:intro", "1:2", "1:2-4", "3:front"
    id: str
    tags: str
    sref: str
    quote: str
    occ: str
    note: str
    row: int          # line number in the TSV (for reports)
    chapter: object = None   # int or 'front'
    verse: object = None     # int, 'intro', 'front'
    verse_end: object = None
    verses: list = field(default_factory=list)

REF = re.compile(r'(front|\d+):(intro|front|\d+)(?:-(\d+)|((?:,\d+)+))?$')

def read_tsv(path, book):
    with open(path, encoding='utf-8') as f:
        lines = f.read().split('\n')
    header = lines[0].split('\t')
    if header != ['Reference', 'ID', 'Tags', 'SupportReference', 'Quote', 'Occurrence', 'Note']:
        raise ValueError(f'{path}: unexpected header {header}')
    notes, problems = [], []
    for i, line in enumerate(lines[1:], start=2):
        if not line.strip(): continue
        c = line.split('\t')
        if len(c) != 7:
            problems.append(f'{book} line {i}: {len(c)} columns'); continue
        n = Note(book, *c, row=i)
        m = REF.match(n.ref)
        if not m:
            # e.g. "1:1,3,5" – unsupported reference shape; reported, not silently dropped
            problems.append(f'{book} line {i} {n.id}: unsupported reference {n.ref!r}'); continue
        n.chapter = 'front' if m.group(1) == 'front' else int(m.group(1))
        if m.group(2) == 'intro':
            n.verse = 'intro'
        elif m.group(2) == 'front':                 # Psalm title: verse 0 in the texts (see bible.split_verses)
            n.verse, n.verses = 'front', [0]
        else:
            n.verse = int(m.group(2))
            if m.group(4):                          # "5:1,3,8,12": a list of verses; placed at the first
                n.verses = [n.verse] + [int(x) for x in m.group(4).strip(',').split(',')]
                n.verse_end = n.verse
            else:
                n.verse_end = int(m.group(3)) if m.group(3) else n.verse
                n.verses = list(range(n.verse, n.verse_end + 1))
        notes.append(n)
    return notes, problems

class Titles:
    """tA and tW article titles from the pinned en_ta / en_tw sources."""
    def __init__(self, ta_dir, tw_dir):
        self.ta_dir, self.tw_dir, self.missing = ta_dir, tw_dir, set()

    def ta(self, slug, manual='translate'):
        p = os.path.join(self.ta_dir, manual, slug, 'title.md')
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f: return f.read().strip()
        self.missing.add(f'ta/{manual}/{slug}'); return None

    def tw(self, path):            # path like "kt/faithful"
        p = os.path.join(self.tw_dir, 'bible', path + '.md')
        if os.path.exists(p):
            with open(p, encoding='utf-8') as f: first = f.readline().strip()
            return first.lstrip('#').strip()
        self.missing.add(f'tw/{path}'); return None

    def rc(self, link):
        m = re.fullmatch(r'rc://[^/]*/ta/man/([^/]+)/([^/\]]+)', link)
        if m:
            if ('ta', f'{m.group(1)}/{m.group(2)}') in getattr(self, 'upstream_missing', set()):
                self.upstream_used.add(f'ta/{m.group(1)}/{m.group(2)}'); return m.group(2)
            return self.ta(m.group(2), m.group(1))
        m = re.fullmatch(r'rc://[^/]*/tw/dict/bible/([^\]]+)', link)
        if m:
            if ('tw', m.group(1)) in getattr(self, 'upstream_missing', set()):     # removed upstream: plain slug
                self.upstream_used.add(f'tw/{m.group(1)}'); return m.group(1).split('/')[-1]
            return self.tw(m.group(1))
        self.missing.add(link); return None

    def set_upstream(self, upstream):
        """rules/ta_upstream.toml [missing]: articles linked upstream but removed; shown as plain text, reported"""
        self.upstream_missing = {(c, k) for c, ks in upstream.get('missing', {}).items() for k in ks}
        self.upstream_used = set()

    def support(self, sref):
        return self.rc(sref) if sref else None

    # links into en_uta / en_utw through the chapter registry (rules/article_chapters.tsv)
    def set_registry(self, registry, projects):
        self.registry, self.projects = registry, projects       # projects: {'ta': 'en_uta', 'tw': 'en_utw'}

    def href(self, link):
        reg = getattr(self, 'registry', None)
        if not reg: return None
        m = re.fullmatch(r'rc://[^/]*/ta/man/([^/]+)/([^/\]]+)', link)
        key = ('ta', f'{m.group(1)}/{m.group(2)}') if m else None
        if not key:
            m = re.fullmatch(r'rc://[^/]*/tw/dict/bible/([^/]+)/([^/\]]+)', link)
            key = ('tw', f'{m.group(1)}/{m.group(2)}') if m else None
        r = reg.get(key) if key else None
        if not r or r['status'] != 'active': return None
        return f'prj:{self.projects[key[0]]} {r["book"]} {r["chapter"]}:1'

    def jmp(self, link, nested=False):
        """\\jmp <title>|link-href="prj:en_uta XXA n:1"\\jmp* (no link-href if the article is not in the registry)"""
        t = self.rc(link)
        if not t: return None
        h = self.href(link)
        p = '\\+' if nested else '\\'
        return f'{p}jmp {t}' + (f'|link-href="{h}"' if h else '') + f'{p}jmp*'

def inline(s, titles, nested=False):
    """inline Markdown -> USFM character markup"""
    def rc(m):
        j = titles.jmp(m.group(1), nested)
        return j if j else m.group(0)                                  # unresolved stays visible -> Q6/Q9 fail
    s = re.sub(r'\[\[(rc://[^\]]+)\]\]', rc, s)                       # T4
    def rc_md(m):                                                      # T4b: [text](rc://*/ta|tw/…) keeps its own text
        h = titles.href(m.group(2))
        if titles.rc(m.group(2)) is None: return m.group(1)
        p = '\\+' if nested else '\\'
        return f'{p}jmp {m.group(1)}' + (f'|link-href="{h}"' if h else '') + f'{p}jmp*'
    s = re.sub(r'\[([^\[\]]+)\]\((rc://[^/]*/(?:ta|tw)/[^)]+)\)', rc_md, s)
    s = re.sub(r'\[([^\[\]]+)\]\(rc://[^)]*\)', r'\1', s)              # T3: other rc links (tN, OBS) -> their text
    s = re.sub(r'\[([^\[\]]+)\]\((https?://[^)]+)\)',                 # T3b: web links -> "text (url)" / "url"
               lambda m: m.group(2) if m.group(1).strip() == m.group(2) else f'{m.group(1)} ({m.group(2)})', s)
    s = re.sub(r'\[([^\[\]]+)\]\((?:\.\./)+[^)]*\.md\)', r'\1', s)    # T3
    s = re.sub(r'\*\*(.+?)\*\*', r'\\zbd \1\\zbd*', s)                # T1 (\zbd: bold, not checked as vernacular)
    s = re.sub(r'(?<!\[)\[([^\[\]]+)\](?!\()', r'“\1”', s)           # T2
    return s

def intro_blocks(md, titles):
    """block-level Markdown of an introduction -> list of (kind, level, usfm_text)
    kind: heading | para | item"""
    blocks, para = [], []
    def flush():
        if para: blocks.append(('para', 0, inline(' '.join(para), titles))); para.clear()
    for line in md.split('\\n'):                                        # T6
        s = line.strip()
        if not s:
            flush(); continue
        h = re.match(r'(#{1,6})\s+(.*)', s)
        li = re.match(r'(\d+\.|[*-])\s+(.*)', s)
        if h:
            flush(); blocks.append(('heading', len(h.group(1)), inline(h.group(2), titles)))
        elif li:
            # outline level from indentation: "1. Opening" -> 1, "    * Greetings" -> 2 (max 3)
            level = min(3, len(re.match(r'\s*', line.replace('\t', '    ')).group(0)) // 2 + 1)
            flush(); text = (li.group(1) + ' ' if li.group(1)[0].isdigit() else '') + li.group(2)
            blocks.append(('item', level, inline(text, titles)))
        else:
            para.append(s)
    flush()
    return blocks

def split_note(note_md):
    """(explanation paragraphs, alternate-translation text or None)   T6, T7"""
    note_md = re.sub(r'^(\\n|\s)+|(\\n|\s)+$', '', note_md)          # stray leading/trailing \n (e.g. ACT 23:1)
    if note_md.count('Alternate translation:') == 1:
        expl, alt = note_md.split('Alternate translation:')
        return [p.strip() for p in expl.split('\\n') if p.strip()], alt.strip()
    return [p.strip() for p in note_md.split('\\n') if p.strip()], None

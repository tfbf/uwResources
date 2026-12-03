"""translationAcademy / translationWords articles -> Paratext extra books (XXA, XXB, XXC), one article per chapter.

Chapter registry (rules/article_chapters.tsv): links into these books are chapter references
("prj:en_uta XXA 12:1"; Paratext 9.5/9.6 do not support anchors), so an article's chapter must never change.
  - the first build numbers articles in tA table-of-contents order (tW: alphabetical by slug)
  - an article keeps its chapter forever; new articles are appended at the end of their book
  - an article that disappears gets a short 'retired' chapter (its number is never reused)
The table of contents at the start of each book keeps the pedagogical order, with links.

Documented transforms (QA3 checks nothing else changes):
  A1 **x** -> \\zbd x\\zbd*   *x* / _x_ -> \\it x\\it*   <sup>x</sup> -> \\sup x\\sup*   <u>x</u> -> \\em x\\em*
  A2 [text](../slug/01.md), [text](../../manual/slug/01.md), [[rc://*/ta/man/manual/slug]], [[rc://*/tw/dict/bible/cat/slug]]
     -> \\jmp text|link-href="…"\\jmp*  (rc links show the article title)
  A3 [text](https://…) -> text (https://…);  <user@host> / <https://…> -> plain;  rc tN links -> their text
  A4 Markdown escapes \\[ \\] \\_ \\* -> the plain character;  footnote \\[^1\\] -> [1]
  A5 code lines (USFM samples) -> \\pi1 with every backslash shown as ＼ (U+FF3C), so Paratext does not read markers
  A6 ![alt](url) -> \\pi1 \\it Image: alt\\it* (url)
  A7 headings -> \\s2/\\s3/\\s4 relative to the article's top heading level;  > / > > -> \\pi1 / \\pi2;  lists -> \\li1-3
     (numbered lists renumbered 1, 2, 3 …);  tables -> \\tr \\th… / \\tc…;  <br> -> new paragraph of the same kind
  A9 link text that is only the target's file name ("abstractnouns") -> the article title ("Abstract Nouns")
  A8 added text: title (\\s1), "This page answers the question: …", "In order to understand this topic, it would be
     good to read: …" (config.yaml dependencies), "Next we recommend you learn about: …" (config.yaml recommended)
"""
import collections, glob, os, re
from .bible import nfc

# ----------------------------------------------------------------------------- sources

def _read(p):
    with open(p, encoding='utf-8') as f: return f.read()

def toc_order(toc_path):
    """[(depth, title, slug or None)] in order"""
    out, stack = [], []
    for line in _read(toc_path).split('\n'):
        m = re.match(r'(\s*)- title: "?(.*?)"?\s*$', line)
        if m:
            ind = len(m.group(1)); stack = [i for i in stack if i < ind] + [ind]
            out.append([len(stack), m.group(2), None]); continue
        m = re.match(r'\s*link: (\S+)', line)
        if m and out: out[-1][2] = m.group(1)
    return [tuple(x) for x in out]

def ta_config(path):
    """{slug: {'recommended': [...], 'dependencies': [...]}} from a tA manual config.yaml"""
    cfg, cur, key = {}, None, None
    if not os.path.exists(path): return cfg
    for line in _read(path).split('\n'):
        if re.match(r'^[A-Za-z0-9_-]+:\s*$', line): cur = line.split(':')[0]; cfg[cur] = {}; continue
        m = re.match(r'^\s+(recommended|dependencies):\s*(\[\])?\s*$', line)
        if m and cur: key = m.group(1); cfg[cur][key] = []; continue
        m = re.match(r'^\s+-\s+(\S+)', line)
        if m and cur and key: cfg[cur][key].append(m.group(1))
    return cfg

class Article:
    def __init__(self, coll, group, slug, title, subtitle, body, rec=(), dep=()):
        self.coll, self.group, self.slug = coll, group, slug
        self.title, self.subtitle, self.body = title, subtitle, body
        self.recommended, self.dependencies = list(rec), list(dep)
    @property
    def key(self): return f'{self.group}/{self.slug}'

def load_ta(ta_dir, aliases=None):
    """articles in first-build order (toc order per manual; articles missing from the toc at the end), problems.
    aliases: {'translate/typo': 'translate/correct'} from rules/ta_upstream.toml"""
    arts, problems = [], []
    aliases = aliases or {}
    for man in ('translate', 'checking', 'intro', 'process'):
        mdir = os.path.join(ta_dir, man)
        cfg = ta_config(os.path.join(mdir, 'config.yaml'))
        folders = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(mdir, '*', '01.md')))
        toc = []
        for s in (s for _, _, s in toc_order(os.path.join(mdir, 'toc.yaml')) if s):
            fixed = aliases.get(f'{man}/{s}', f'{man}/{s}').split('/', 1)[1]
            if fixed != s: problems.append(f'UPSTREAM tA {man}: toc link "{s}" corrected to "{fixed}"')
            toc.append(fixed)
        for s in toc:
            if s not in folders: problems.append(f'tA {man}: toc links to "{s}", which has no article folder')
        order = [s for s in toc if s in folders] + [s for s in folders if s not in toc]
        for s in folders:
            if s not in toc: problems.append(f'tA {man}: article "{s}" is not in the table of contents (placed at the end)')
        for s in order:
            d = os.path.join(mdir, s)
            sub = os.path.join(d, 'sub-title.md')
            arts.append(Article('ta', man, s, _read(os.path.join(d, 'title.md')).strip(),
                                _read(sub).strip() if os.path.exists(sub) else '', _read(os.path.join(d, '01.md')),
                                cfg.get(s, {}).get('recommended', []), cfg.get(s, {}).get('dependencies', [])))
    return arts, problems

def load_tw(tw_dir):
    arts = []
    for cat in ('kt', 'names', 'other'):
        for p in sorted(glob.glob(os.path.join(tw_dir, 'bible', cat, '*.md'))):
            text = _read(p)
            first, _, rest = text.partition('\n')
            arts.append(Article('tw', cat, os.path.splitext(os.path.basename(p))[0], first.lstrip('#').strip(), '', rest))
    return arts, []

# ----------------------------------------------------------------------------- chapter registry

REG_COLS = ['collection', 'key', 'book', 'chapter', 'assigned_in', 'status']

def load_registry(path):
    rows = {}
    if os.path.exists(path):
        lines = _read(path).split('\n')
        assert lines[0].split('\t') == REG_COLS, f'{path}: unexpected header'
        for ln in lines[1:]:
            if ln.strip():
                r = dict(zip(REG_COLS, ln.split('\t'))); rows[(r['collection'], r['key'])] = r
    return rows

def save_registry(path, rows):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\t'.join(REG_COLS) + '\n')
        for r in sorted(rows.values(), key=lambda r: (r['collection'], r['book'], int(r['chapter']))):
            f.write('\t'.join(r[c] for c in REG_COLS) + '\n')

def assign_chapters(arts, books_of_group, registry, coll, tag):
    """updates registry in place; returns (new rows, retired rows, problems)"""
    before = {k: (r['book'], r['chapter']) for k, r in registry.items()}
    new, retired, problems = [], [], []
    last = collections.Counter()
    for (c, _), r in registry.items():
        if c == coll: last[r['book']] = max(last[r['book']], int(r['chapter']))
    present = set()
    for a in arts:
        k = (coll, a.key); present.add(k)
        if k in registry:
            registry[k]['status'] = 'active'; continue
        book = books_of_group[a.group]
        last[book] += 1
        registry[k] = dict(collection=coll, key=a.key, book=book, chapter=str(last[book]), assigned_in=tag, status='active')
        new.append(registry[k])
    for k, r in registry.items():
        if r['collection'] == coll and k not in present and r['status'] == 'active':
            r['status'] = 'retired'; retired.append(r)
    for k, bc in before.items():
        if (registry[k]['book'], registry[k]['chapter']) != bc: problems.append(f'REG: chapter of {k} changed')
    seen = collections.Counter((r['collection'], r['book'], r['chapter']) for r in registry.values())
    problems += [f'REG: chapter used twice: {x}' for x, n in seen.items() if n > 1]
    return new, retired, problems

class Links:
    """resolves tA/tW links to Paratext references using the registry"""
    def __init__(self, registry, cfg, titles_of, upstream=None):
        self.reg, self.cfg, self.titles_of = registry, cfg, titles_of     # titles_of: {(coll, key): title}
        up = upstream or {}
        self.aliases = {tuple(k.split(':', 1)): tuple(v.split(':', 1)) for k, v in up.get('aliases', {}).items()}
        self.missing = {(c, k) for c, ks in up.get('missing', {}).items() for k in ks}

    def canon(self, coll, key):
        return self.aliases.get((coll, key), (coll, key))

    def known_missing(self, coll, key):
        return (coll, key) in self.missing

    def href(self, coll, key, from_coll):
        coll, key = self.canon(coll, key)
        r = self.reg.get((coll, key))
        if not r: return None
        ref = f'{r["book"]} {r["chapter"]}:1'
        return ref if coll == from_coll else f'prj:{self.cfg[coll]["project"]} {ref}'

    def title(self, coll, key):
        return self.titles_of.get(self.canon(coll, key))

# ----------------------------------------------------------------------------- Markdown -> USFM

def link_display(links, target_key, text):
    """A9: link text that is only the target's file name (e.g. 'abstractnouns', 'believe') is shown as the
    article title ('Abstract Nouns', 'believe, belief, unbelief …'); hand-written link text is kept."""
    slug = target_key[1].split('/')[-1]
    norm = lambda x: re.sub(r'[\s_-]', '', x).lower()
    bare = re.sub(r'^(figs|grammar|translate|writing|guidelines|bita)-', '', slug)   # "abstractnouns" for figs-abstractnouns
    if norm(text) in (norm(slug), norm(bare)):
        return links.title(*target_key) or text
    return text

ESC = {'[':'\uE000', ']': '\uE001', '_': '\uE002', '*': '\uE003', '(': '\uE004', ')': '\uE005', '#': '\uE006', '|': '\uE007'}
UNESC = {v: k for k, v in ESC.items()}
STAR = chr(0xE00F)            # placeholder for the '*' of generated USFM closing markers

def _nest(line):
    """USFM 3: a character style opened inside another one is written with '+' (\\+jmp …\\+jmp*)"""
    out, stack, pos = [], [], 0
    for m in re.finditer(r'\\\+?([a-z0-9]+)(\*?)', line):
        name, closing = m.group(1), m.group(2) == '*'
        if name not in ('zbd', 'it', 'em', 'sup', 'jmp', 'bd'):
            continue
        out.append(line[pos:m.start()]); pos = m.end()
        if closing:
            depth = len(stack) - 1 - stack[::-1].index(name) if name in stack else len(stack) - 1
            stack = stack[:depth] if depth >= 0 else stack
            out.append(('\\+' if depth > 0 else '\\') + name + '*')
        else:
            out.append(('\\+' if stack else '\\') + name); stack.append(name)
    out.append(line[pos:])
    return ''.join(out)

class Converter:
    def __init__(self, links, coll, group, slug, problems):
        self.links, self.coll, self.group, self.slug, self.problems = links, coll, group, slug, problems

    def _resolve_target(self, target):
        """markdown link target -> (coll, key) or None"""
        t = target.strip()
        m = re.fullmatch(r'(?:\.\./)+(?:(intro|process|translate|checking)/)?([A-Za-z0-9_-]+)/01\.md', t)
        if m and self.coll == 'ta':
            return 'ta', f'{m.group(1) or self.group}/{m.group(2)}'
        m = re.fullmatch(r'(?:\.\./)+(?:(kt|names|other)/)?([A-Za-z0-9_-]+)\.md', t)
        if m and self.coll == 'tw':
            return 'tw', f'{m.group(1) or self.group}/{m.group(2)}'
        m = re.fullmatch(r'rc://[^/]*/ta/man/([^/]+)/([^/\]]+)', t)
        if m: return 'ta', f'{m.group(1)}/{m.group(2)}'
        m = re.fullmatch(r'rc://[^/]*/tw/dict/bible/([^/]+)/([^/\]]+)', t)
        if m: return 'tw', f'{m.group(1)}/{m.group(2)}'
        return None

    def _jmp(self, text, target):
        r = self._resolve_target(target)
        if not r:
            return None
        if text is not None:
            text = link_display(self.links, r, text)                                         # A9
        href = self.links.href(*r, self.coll)
        if self.links.canon(*r) != r:
            self.problems.append(f'UPSTREAM {self.coll} {self.group}/{self.slug}: link {target} corrected to {self.links.canon(*r)[1]}')
        if not href:
            if self.links.known_missing(*r):
                self.problems.append(f'UPSTREAM {self.coll} {self.group}/{self.slug}: link to missing article {r[1]} (plain text)')
            else:
                self.problems.append(f'{self.coll} {self.group}/{self.slug}: link target {target} not found')
            return text if text is not None else r[1].split('/')[-1]
        text = text if text is not None else (self.links.title(*r) or r[1])
        return f'\\jmp {text}|link-href="{href}"\\jmp{STAR}'

    def inline(self, s):
        for k, v in ESC.items(): s = s.replace('\\' + k, v)                                   # A4
        s = s.replace('\\', '\uFF3C')       # A5: any remaining backslash is literal text (e.g. \u2018\c 1\u2019), never a marker
        s = re.sub(r'\uE000\^(\d+)\uE001', r'[\1]', s)                                          # footnote marks
        def rc(m):
            j = self._jmp(None, m.group(1))
            return j if j else m.group(0)
        s = re.sub(r'\[\[(rc://[^\]]+)\]\]', rc, s)                                            # A2
        # generated closing markers are written with STAR (U+E00F) until the end, so the emphasis
        # patterns below only ever see Markdown asterisks
        wrap = lambda tag: (lambda m: f'\\{tag} {m.group(1)}\\{tag}{STAR}')
        s = re.sub(r'!\[([^\]]*)\]\(([^)]*)\)', lambda m: f'\\it Image: {m.group(1)}\\it{STAR} ({m.group(2)})', s)  # A6
        def mdlink(m):
            text, target = m.group(1), m.group(2)
            if re.match(r'https?://', target): return f'{text} ({target})'                     # A3
            if re.match(r'rc://[^/]*/tn/', target): return text
            j = self._jmp(text, target)
            if j: return j
            self.problems.append(f'{self.coll} {self.group}/{self.slug}: unhandled link ({target})'); return text
        s = re.sub(r'\[([^\[\]]+)\]\(([^)]+)\)', mdlink, s)
        s = re.sub(r'<([^<>\s]+@[^<>\s]+)>', r'\1', s)
        s = re.sub(r'<(https?://[^<>\s]+)>', r'\1', s)
        s = re.sub(r'\*\*(.+?)\*\*', wrap('zbd'), s)                                            # A1
        s = re.sub(r'(?<![\w\\])__(?!\s)(.+?)(?<!\s)__(?!\w)', wrap('zbd'), s)                 # A1: __x__ is bold too
        s = re.sub(r'(?<![\w*])\*(?!\s)([^*]+?)(?<!\s)\*(?![\w*])', wrap('it'), s)
        s = re.sub(r'(?<![\w\\])_(?!\s)([^_]+?)(?<!\s)_(?![\w])', wrap('it'), s)
        # a space just inside <sup> must move outside: in USFM the space after \sup is a separator, not content
        s = re.sub(r'<sup>(\s*)(.*?)</sup>', lambda m: f'{" " if m.group(1) else ""}\\sup {m.group(2)}\\sup{STAR}', s)
        s = re.sub(r'<u>(.*?)</u>', wrap('em'), s)
        for v, k in UNESC.items(): s = s.replace(v, k)
        s = s.replace(STAR, '*')
        return _nest(re.sub(r'\s+', ' ', s).strip())

    def blocks(self, md):
        """Markdown body -> list of USFM lines"""
        lines = md.replace('\r\n', '\n').split('\n')
        expanded = []
        for ln in lines:                                    # <br> -> separate lines of the same block type
            parts = re.split(r'<br\s*/?>', ln)
            prefix = re.match(r'\s*(>\s*)*', ln).group(0) if len(parts) > 1 else ''
            expanded.append(parts[0])
            for p in parts[1:]:
                expanded.append('\x00BR')
                if p.strip(): expanded.append(prefix + p.strip())
        heads = [len(m.group(1)) for l in expanded for m in [re.match(r'(#{1,6})\s', l.strip())] if m]
        top = min(heads) if heads else 3
        out, para, para_style = [], [], None
        counters = collections.defaultdict(int)
        table = []

        def flush():
            nonlocal para, para_style
            if para:
                out.append(f'\\{para_style} ' + self.inline(' '.join(para)))
            para, para_style = [], None

        def flush_table():
            nonlocal table
            if len(table) == 1 and re.search(r'\|\s*\|\s*:?-{3,}', table[0]):
                # upstream table whose rows were flattened onto one line ("| a | b | | --- | --- | | c | d |"):
                # split the rows at each empty cell pair
                self.problems.append(f'UPSTREAM {self.coll} {self.group}/{self.slug}: table rows on one line (rebuilt)')
                table = ['| ' + r.strip() + ' |' for r in re.split(r'\|\s*\|', table[0].strip().strip('|'))]
            if table:
                rows = [r for r in table if not re.fullmatch(r'\|?\s*:?-{2,}.*', r.replace(' ', ''))]
                for i, r in enumerate(rows):
                    cells = [c.strip() for c in r.strip().strip('|').split('|')]
                    tag = 'th' if i == 0 and len(table) > 1 and re.fullmatch(r'\|?[\s:|-]+\|?', table[1]) else 'tc'
                    out.append('\\tr ' + ' '.join(f'\\{tag}{j + 1} {self.inline(c)}' for j, c in enumerate(cells)))
                table = []

        for raw in expanded:
            if raw == '\x00BR':
                flush(); continue
            s = raw.rstrip()
            st = s.strip()
            if re.match(r'\\[a-z]+\d?\b', st):                                  # A5 USFM sample line
                flush(); flush_table(); counters.clear()
                out.append('\\pi1 ' + st.replace('\\', '\uFF3C')); continue
            if st.startswith('|'):
                flush(); table.append(st); continue
            flush_table()
            if not st:
                flush(); continue
            m = re.match(r'(#{1,6})\s+(.*)', st)
            if m:
                flush(); counters.clear()
                level = min(4, 2 + len(m.group(1)) - top)
                out.append(f'\\s{level} ' + self.inline(m.group(2).strip().rstrip('#').strip())); continue
            m = re.match(r'((?:>\s*)+)(.*)', st)
            if m:
                depth = min(3, m.group(1).count('>'))
                text = m.group(2).strip()
                if para_style != f'pi{depth}': flush()
                if not text: flush(); continue
                para_style = f'pi{depth}'; para.append(text); continue
            m = re.match(r'(\s*)([*+-]|\d+\.)\s+(.*)', s)
            if m and not re.fullmatch(r'\s*(\*\s*){3,}', s):
                flush()
                level = min(3, len(m.group(1).replace('\t', '    ')) // 2 + 1)
                for deeper in [k for k in counters if k > level]: del counters[deeper]
                if m.group(2)[0].isdigit():
                    counters[level] += 1; text = f'{counters[level]}. {m.group(3)}'
                else:
                    counters[level] = 0; text = m.group(3)
                para_style = f'li{level}'; para.append(text); flush(); continue
            m = re.match(r'!\[([^\]]*)\]\(([^)]*)\)$', st)
            if m:
                flush(); out.append(f'\\pi1 \\it Image: {m.group(1)}\\it* ({m.group(2)})'); continue
            if para_style and para_style.startswith('li') and s.startswith('  '):
                para.append(st); continue                                       # list item continuation
            if para_style not in (None, 'p'): flush()
            counters.clear()
            para_style = 'p'; para.append(st)
        flush(); flush_table()
        return out

# ----------------------------------------------------------------------------- books

def article_chapter(a, chapter, links, problems, conv=None):
    conv = conv or Converter(links, a.coll, a.group, a.slug, problems)        # dictionary.py passes its own
    out = [f'\\c {chapter}', f'\\s1 {conv.inline(a.title)} \\zid {a.coll}:{a.key}\\zid*']
    if a.coll == 'tw':                                   # A8: tW has no question line; show its category
        first = '\\it ' + {'kt': 'Key Term', 'names': 'Name', 'other': 'Other Term'}[a.group] + '\\it*'
    else:
        first = f'\\it This page answers the question: {conv.inline(a.subtitle)}\\it*' if a.subtitle else ''
    out.append(('\\p \\v 1 ' + first).rstrip())
    def linklist(label, slugs):
        items = []
        for s in slugs:
            k = s if '/' in s else f'{a.group}/{s}'
            if (a.coll, k) not in links.reg:                      # dependency in another manual
                k = next((kk for (c, kk) in links.reg if c == a.coll and kk.endswith('/' + s)), k)
            href = links.href(a.coll, k, a.coll)
            t = links.title(a.coll, k)
            if href and t: items.append(f'\\jmp {t}|link-href="{href}"\\jmp*')
            elif links.known_missing(a.coll, k):
                problems.append(f'UPSTREAM {a.coll} {a.key}: {label} missing article "{s}" (left out)')
            else: problems.append(f'{a.coll} {a.key}: {label} "{s}" not found')
        return f'\\p \\it {label}\\it* ' + '; '.join(items) if items else None
    dep = linklist('In order to understand this topic, it would be good to read:', a.dependencies)
    if dep: out.append(dep)
    body = conv.blocks(a.body)
    # drop a first heading that repeats the article title (common in tW: "# faith" already used as title)
    out += body
    rec = linklist('Next we recommend you learn about:', a.recommended)
    if rec: out.append(rec)
    return out

def retired_chapter(chapter, key, coll):
    return [f'\\c {chapter}', f'\\s1 (retired) {key} \\zid {coll}:{key}\\zid*',
            f'\\p \\v 1 \\it This article is no longer part of the current release.\\it*']

def toc_lines(entries, links, coll):
    """entries: [(depth, title, key or None)] -> \\io lines with links"""
    out = []
    for depth, title, key in entries:
        lvl = min(4, depth)
        href = links.href(coll, key, coll) if key else None
        out.append(f'\\io{lvl} ' + (f'\\jmp {title}|link-href="{href}"\\jmp*' if href else title))
    return out

def render_books(arts, registry, links, cfg_coll, coll, tag, lock_line, tocs, rules=None):
    """returns ({book: usfm}, problems)"""
    problems = []
    by_book = collections.defaultdict(list)
    for (c, k), r in registry.items():
        if c == coll: by_book[r['book']].append((int(r['chapter']), k, r['status']))
    art_of = {a.key: a for a in arts}
    books = {}
    for book in sorted(by_book):
        chapters = sorted(by_book[book])
        title = cfg_coll['book_titles'][book]
        out = [f'\\id {book} {cfg_coll["title"]}: {title} ({tag}) for Paratext', '\\usfm 3.0', '\\ide UTF-8',
               f'\\rem Generated by utnbuild from: {lock_line}. Licence: CC BY-SA 4.0.',
               f'\\h {title}', f'\\toc1 {cfg_coll["title"]}: {title}', f'\\toc2 {title}', f'\\toc3 {book}',
               f'\\mt2 {cfg_coll["title"]}', f'\\mt1 {title}', '\\imt1 Contents']
        out += toc_lines(tocs.get(book, []), links, coll)
        out.append(f'\\ipi \\it Source: {cfg_coll["title"]} {tag} (unfoldingWord, CC BY-SA 4.0). '
                   f'Chapter numbers are permanent; new articles are added at the end.\\it*')
        for n, (ch, key, status) in enumerate(chapters, start=1):
            if ch != n: problems.append(f'{book}: chapter numbers not contiguous at {ch}')
            if status == 'active' and key in art_of:
                out += article_chapter(art_of[key], ch, links, problems)
            else:
                out += retired_chapter(ch, key, coll)
        text = '\n'.join(nfc(l) for l in out) + '\n'
        if rules is not None:
            text, _ = rules.apply(text)
        books[book] = text
    return books, problems

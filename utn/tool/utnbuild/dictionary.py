"""tA / tW as Paratext XML dictionary projects (project type XmlDictionary, modelled on KTOTxml).

Pipeline per article: Markdown -> USFM lines (the proven articles.Converter, same transforms and upstream fixes
as en_uta / en_utw) -> dictionary XML. Only the link targets differ:
  tA/tW article  -> prj:<dictionary>,<key>         (entry in en_uta_d / en_utw_d)
  Bible verse    -> BOOK.C.V                       (scrolls the Scripture windows; scroll group decides which)
                    prj:en_ust,BOOK.C.V            (only for citations labelled UST)
  web page       -> the URL
Entry keys come from rules/dict_keys.tsv (permanent) and rules/dict_key_overrides.toml (clash qualifiers)."""
import csv, html, os, re
from . import articles

B = chr(92)
PH_OPEN, PH_MID, PH_END = chr(0xE010), chr(0xE011), chr(0xE012)    # verse-link placeholder through the Converter

# ----------------------------------------------------------------------------- keys

KEY_COLS = ['collection', 'article', 'key', 'assigned_in', 'status']
CATEGORY = {'kt': 'Key Term', 'names': 'Name', 'other': 'Other Term'}

def auto_key(a):
    if a.coll == 'ta': return a.title.strip()
    norm = lambda x: re.sub(r'[^a-z0-9]', '', x.lower())
    terms = [t.strip() for t in a.title.split(',') if t.strip()]
    return next((t for t in terms if norm(t) == norm(a.slug)), terms[0])

def load_keys(path):
    if not os.path.exists(path): return {}
    with open(path, encoding='utf-8', newline='') as f:
        return {(r['collection'], r['article']): r for r in csv.DictReader(f, delimiter='\t')}

def save_keys(path, rows):
    with open(path, 'w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, KEY_COLS, delimiter='\t', lineterminator='\n')
        w.writeheader()
        for k in sorted(rows, key=lambda k: (k[0], rows[k]['key'].casefold(), k[1])): w.writerow(rows[k])

def assign_keys(arts, coll, registry, overrides, tag):
    """registry rows are never changed except status active <-> retired. Returns (new, retired, problems)."""
    problems, new, retired = [], [], []
    current = {a.key: a for a in arts}
    taken = {r['key'].casefold(): k for k, r in registry.items()}     # every key ever used, in both collections
    for a in arts:
        if (coll, a.key) in registry:
            r = registry[(coll, a.key)]
            if r['status'] != 'active': r['status'] = 'active'
            continue
        key = overrides.get(a.key, auto_key(a))
        if ',' in key: problems.append(f'QD5 {coll} {a.key}: key "{key}" contains a comma'); continue
        if key.casefold() in taken:
            problems.append(f'QD5 {coll} {a.key}: key "{key}" is already used by {taken[key.casefold()]}; '
                            f'add a qualifier in rules/dict_key_overrides.toml'); continue
        registry[(coll, a.key)] = dict(collection=coll, article=a.key, key=key, assigned_in=tag, status='active')
        taken[key.casefold()] = (coll, a.key); new.append(key)
    for (c, k), r in registry.items():
        if c == coll and k not in current and r['status'] == 'active':
            r['status'] = 'retired'; retired.append(r['key'])
    for k in overrides:
        if k not in current: problems.append(f'QD5 {coll}: override for "{k}", which is not a current article (stale?)')
    return new, retired, problems

# ----------------------------------------------------------------------------- links

class DictLinks(articles.Links):
    """article links -> 'dict:<coll>:<article>' (resolved to prj:<dictionary>,<key> when writing XML)"""
    def __init__(self, base, current):
        self.__dict__.update(base.__dict__)
        self.current = current                                          # {(coll, article key)}
    def href(self, coll, key, from_coll):
        coll, key = self.canon(coll, key)
        return f'dict:{coll}:{key}' if (coll, key) in self.current else None

class Verses:
    """which verses exist (ULT for plain links, UST for UST-labelled citations) and book names -> codes"""
    def __init__(self, ult, ust, booknames, vrs=None):
        # ult: {book: set((c, v))}; ust: {book: (set((c, v)), {(c, first): last} bridges)}; booknames: {name: code}
        # vrs: {book: set((c, v))} from English versification, for books the ULT does not have yet. A plain
        # BOOK.C.V link scrolls whatever Bibles are in the scroll group, so it does not need the ULT to have the book.
        self.ult, self.ust, self.names = ult, ust, booknames
        self.vrs = vrs or {}
        self.names_re = '|'.join(sorted(map(re.escape, booknames), key=len, reverse=True))
        self.cite = re.compile(r'(?<![\w])(' + self.names_re + r') (\d+):(\d+)([a-z]?)((?:[-–]\d+(?::\d+)?[a-z]?|,\s?\d+[a-z]?)*)'
                               r'(?: (ULT|UST|ESV|ASV|KJV|NIV|NASB|RSV|ULB|UDB|GNT))?(?![\w:])')

    def scroll_verses(self, book):
        return self.ult.get(book) or self.vrs.get(book, set())

    def target(self, book, c, v, version='ULT'):
        """href or None (book or verse not in the text)"""
        c, v = int(c), int(v)
        if version == 'UST':
            if book not in self.ust: return None
            vs, bridges = self.ust[book]
            for (cc, first), last in bridges.items():                   # a verse inside a UST bridge -> the bridge
                if cc == c and first <= v <= last: return f'prj:en_ust,{book}.{c}.{first}'
            return f'prj:en_ust,{book}.{c}.{v}' if (c, v) in vs else None
        return f'{book}.{c}.{v}' if (c, v) in self.scroll_verses(book) else None

class DictConverter(articles.Converter):
    """articles.Converter plus verse links: rc://*/tn/help/<book>/<c>/<v> links and plain-text citations"""
    def __init__(self, links, coll, group, slug, problems, verses, stats):
        super().__init__(links, coll, group, slug, problems)
        self.verses, self.stats = verses, stats

    def inline(self, s):
        def tn(m):
            text, book, c, v = m.group(1), m.group(2).upper(), m.group(3), m.group(4)
            if book == 'OBS': self.stats['obs'] += 1; return m.group(0)              # Open Bible Stories: plain
            href = self.verses.target(book, c, v)
            if not href:
                self.stats['no_target'] += 1
                self.problems.append(f'WARN {self.coll} {self.group}/{self.slug}: {book} {int(c)}:{int(v)} not in en_ult (plain text)')
                return m.group(0)
            self.stats['verse_links'] += 1
            return f'{PH_OPEN}{text}{PH_MID}{href}{PH_END}'
        s = re.sub(r'\[([^\[\]]+)\]\(rc://[^/)]*/tn/help/([a-z0-9]{3})/(\d+)/(\d+)\)', tn, s)
        out = super().inline(s)
        out = re.sub(re.escape(PH_OPEN) + '(.*?)' + re.escape(PH_MID) + '(.*?)' + re.escape(PH_END),
                     lambda m: f'{B}jmp {m.group(1)}|link-href="verse:{m.group(2)}"{B}jmp*', out)
        parts = re.split(r'(\\\+?jmp .*?\\\+?jmp\*)', out)                              # never cite inside a link
        out = ''.join(p if p.startswith(B) and 'jmp' in p[:5] else self.verses.cite.sub(self._cite, p) for p in parts)
        return articles._nest(out)

    def _cite(self, m):
        name, c, v, label = m.group(1), m.group(2), m.group(3), m.group(6)
        book = self.verses.names[name]
        if label and label not in ('ULT', 'UST'):
            self.stats['other_version'] += 1; return m.group(0)                     # ESV/ASV…: not our text
        href = self.verses.target(book, c, v, label or 'ULT')
        if not href:
            self.stats['no_target'] += 1
            self.problems.append(f'WARN {self.coll} {self.group}/{self.slug}: citation "{m.group(0)}" has no verse in '
                                 f'{"en_ust" if label == "UST" else "en_ult"} (plain text)')
            return m.group(0)
        self.stats['ust_links' if label == 'UST' else 'citations'] += 1
        return f'{B}jmp {m.group(0)}|link-href="verse:{href}"{B}jmp*'

# ----------------------------------------------------------------------------- USFM lines -> XML

INLINE = {'zbd': 'strong', 'bd': 'strong', 'it': 'em', 'em': 'u', 'sup': 'sup', 'jmp': 'ref'}
SEE = ('In order to understand this topic, it would be good to read:', 'Next we recommend you learn about:')

def inline_xml(s, href_of):
    """USFM character markup -> XML. href_of(href) -> final href or None (link shown as plain text)"""
    out, stack, pos = [], [], 0
    tok = re.compile(r'\\\+?([a-z]+\d*)(\*|\s|$)|\|link-href="([^"]*)"')
    pending_href = None
    for m in tok.finditer(s):
        out.append(html.escape(s[pos:m.start()].replace('＼', B), quote=False)); pos = m.end()
        if m.group(3) is not None:                                   # attribute of the open \jmp
            href = href_of(m.group(3))
            # rewrite the <ref> opened for this jmp
            i = max(j for j, x in enumerate(out) if x.startswith('<ref'))
            out[i] = f'<ref href="{html.escape(href)}">' if href else '<span class="nolink">'
            if not href: stack[-1] = 'span'
            continue
        name, closing = m.group(1), m.group(2) == '*'
        tag = INLINE.get(name)
        if tag is None: raise ValueError(f'unexpected USFM marker \\{name} in {s[:80]!r}')
        if closing:
            t = stack.pop()
            out.append(f'</{t}>')
        else:
            out.append('<ref>' if tag == 'ref' else f'<{tag}>'); stack.append(tag)
    out.append(html.escape(s[pos:].replace('＼', B), quote=False))
    if stack: raise ValueError(f'unclosed {stack} in {s[:80]!r}')
    return ''.join(out)

def lines_to_xml(lines, href_of):
    """article USFM lines (after \\c / \\s1 / \\p \\v 1, which the caller handles) -> XML block elements"""
    out, i = [], 0
    while i < len(lines):
        ln = lines[i]
        m = re.match(r'\\(s|pi|p|li|tr)(\d*)(?: (.*))?$', ln)
        if not m: raise ValueError(f'unexpected line {ln[:80]!r}')
        mk, n, rest = m.group(1), m.group(2), m.group(3) or ''
        if mk == 's':
            out.append(f'<h{n}>{inline_xml(rest, href_of)}</h{n}>'); i += 1
        elif mk == 'p':
            if any(rest.startswith(f'{B}it {t}') for t in SEE):
                out.append(f'<see>{inline_xml(rest, href_of)}</see>')
            else:
                out.append(f'<p>{inline_xml(rest, href_of)}</p>')
            i += 1
        elif mk == 'li':
            out.append(f'<item level="{n}">{inline_xml(rest, href_of)}</item>'); i += 1
        elif mk == 'pi':                                              # quoted examples: consecutive lines, one box
            box = []
            while i < len(lines) and re.match(r'\\pi\d', lines[i]):
                mm = re.match(r'\\pi(\d) ?(.*)$', lines[i])
                box.append(f'<p level="{mm.group(1)}">{inline_xml(mm.group(2), href_of)}</p>'); i += 1
            out.append('<example>' + ''.join(box) + '</example>')
        else:                                                          # table rows
            rows = []
            while i < len(lines) and lines[i].startswith(B + 'tr '):
                cells = re.findall(r'\\(th|tc)\d+ (.*?)(?= \\t[hc]\d+ |$)', lines[i][4:])
                rows.append('<tr>' + ''.join(f'<{t.replace("tc", "td")}>{inline_xml(c, href_of)}</{t.replace("tc", "td")}>'
                                             for t, c in cells) + '</tr>'); i += 1
            out.append('<table>' + ''.join(rows) + '</table>')
    return ''.join(out)

def entry_xml(a, key, links, problems, verses, stats, rules, href_of):
    """one <entry>; also returns the USFM lines it was made from (for the checks)"""
    conv = DictConverter(links, a.coll, a.group, a.slug, problems, verses, stats)
    lines = articles.article_chapter(a, 1, links, problems, conv)
    text ='\n'.join(articles.nfc(l) for l in lines)
    if rules is not None: text, _ = rules.apply(text)
    lines = text.split('\n')
    assert lines[0] == B + 'c 1' and lines[1].startswith(B + 's1 ') and lines[2].startswith(B + 'p ' + B + 'v 1'), lines[:3]
    title = re.sub(r' \\zid [^\\]*\\zid\*$', '', lines[1][4:])
    first = re.sub(r'^\\p \\v 1 ?', '', lines[2])
    if a.coll == 'tw': first = CATEGORY[a.group]
    form = (f'<form><span lang="en">{inline_xml(title, href_of)}</span>'
            + (f'<gloss>{inline_xml(first, href_of)}</gloss>' if first else '') + '</form>')
    body = lines_to_xml(lines[3:], href_of)
    return f'<entry lemma="{html.escape(key)}">{form}<summary>{body}</summary></entry>', lines

# ----------------------------------------------------------------------------- checks
"""QD1 every current article is one entry (by key), nothing extra; index.xml lists exactly the entries
QD2 every link lands: dictionary links on an existing key, verse links on a verse in en_ult (en_ust for UST)
QD3 wording unchanged: XML -> plain text vs Markdown -> plain text (independent paths, as QA3 for en_uta/en_utw)
QD4 well-formed XML, NFC, no conversion leftovers or private-use placeholders
QD5 keys: no comma, unique without regard to capitals, registry rows never change (assign_keys)"""
import unicodedata, xml.etree.ElementTree as ET
from . import articles_validate

LEFTOVERS_XML = ['**', '[[', ']]', 'rc://', '](', B + 'zbd', B + 'jmp', B + '+', B + 'zid', 'link-href', '<br', 'dict:', 'verse:']

def _plain_xml(el):
    parts = []
    for child in el:
        if child.tag == 'see': continue
        if child.tag in ('example', 'table', 'tr'):
            parts.append(_plain_xml(child)); continue
        t = ''.join(child.itertext())
        if child.tag == 'item': t = re.sub(r'^\d+\. ', '', t)
        parts.append(t)
    return ' '.join(parts)

def validate(xml_text, index_text, arts, keys, coll, keys_of_dict, verses, rc_title, link_text_for):
    """keys: {article key: entry key} for this collection; keys_of_dict: {project: set(keys)}"""
    fail, warn = [], []
    try:
        root = ET.fromstring(xml_text.lstrip(chr(0xFEFF)).encode('utf-8'))
    except ET.ParseError as e:
        return [f'QD4 {coll}: XML not well-formed: {e}'], warn
    if unicodedata.normalize('NFC', xml_text) != xml_text: fail.append(f'QD4 {coll}: not NFC')
    for ch in set(xml_text):
        if 0xE000 <= ord(ch) <= 0xF8FF: fail.append(f'QD4 {coll}: private-use character U+{ord(ch):04X} left in the text')
    for bad in LEFTOVERS_XML:
        for t in root.itertext():
            if bad in t: fail.append(f'QD4 {coll}: leftover {bad!r} in "{t[:60]}"'); break
    # QD1
    lemmas = [e.get('lemma') for e in root.findall('entry')]
    if len(lemmas) != len(set(lemmas)): fail.append(f'QD1 {coll}: duplicate entry keys')
    expected = set(keys.values())
    for k in sorted(expected - set(lemmas)): fail.append(f'QD1 {coll}: missing entry "{k}"')
    for k in sorted(set(lemmas) - expected): fail.append(f'QD1 {coll}: unexpected entry "{k}"')
    idx = [e.text for e in ET.fromstring(index_text.lstrip(chr(0xFEFF)).encode('utf-8')).findall('entry')]
    if idx != lemmas: fail.append(f'QD1 {coll}: index.xml does not list exactly the entries in order')
    # QD2
    for r in root.iter('ref'):
        h = r.get('href') or ''
        m = re.fullmatch(r'prj:([^,]+),(.+)', h)
        if m and m.group(1) in keys_of_dict:
            if m.group(2) not in keys_of_dict[m.group(1)]: fail.append(f'QD2 {coll}: link to missing entry {h}')
            continue
        m = re.fullmatch(r'(prj:en_ust,)?([A-Z0-9]{3})\.(\d+)\.(\d+)', h)
        if m:
            book, c, v = m.group(2), int(m.group(3)), int(m.group(4))
            vs = verses.ust.get(book, (set(),))[0] if m.group(1) else verses.scroll_verses(book)
            if (c, v) not in vs: fail.append(f'QD2 {coll}: link to a verse that does not exist: {h}')
            continue
        if re.match(r'https?://', h): continue
        fail.append(f'QD2 {coll}: unexpected link {h!r}')
    for s in root.iter('span'):
        if s.get('class') == 'nolink': fail.append(f'QD2 {coll}: unresolved link "{"".join(s.itertext())[:40]}"')
    # QD3
    art_of = {a.key: a for a in arts}
    by_lemma = {e.get('lemma'): e for e in root.findall('entry')}
    for akey, k in keys.items():
        a, e = art_of.get(akey), by_lemma.get(k)
        if a is None or e is None: continue
        x = articles_validate._norm(_plain_xml(e.find('summary')).replace('ʼ', '’'))
        s = articles_validate._plain_md(a.body, rc_title, link_text_for(a))
        if x != s:
            j = next((i for i in range(min(len(x), len(s))) if x[i] != s[i]), min(len(x), len(s)))
            fail.append(f'QD3 {coll} {akey}: text differs at {j}: xml …{x[max(0, j - 40):j + 40]!r} vs md …{s[max(0, j - 40):j + 40]!r}')
    return fail, warn

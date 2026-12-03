"""Prototype: tA and tW as Paratext XML dictionaries (project type XmlDictionary, modelled on KTOTxml).

  python -I -X utf8 design/dict_prototype.py            # build -> build/en/dicttest/
  python -I -X utf8 design/dict_prototype.py install    # Paratext closed: create utadtest + utwdtest, add XXF link test to en_utq
  python -I -X utf8 design/dict_prototype.py remove     # Paratext closed: remove both test projects and XXF again

Two small dictionaries (3 tA + 3 tW articles, plus a "Link test" entry each) and an XXF book in en_utq,
to find out which link forms Paratext 9.5 follows. Nothing here is used by the real builds."""
import datetime, glob, hashlib, html, json, os, re, shutil, subprocess, sys, uuid
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import header
from utnbuild.pipeline import BOOKNUM, source_file

PT = 'C:/My Paratext 9 Projects'
OUT = os.path.join(ROOT, 'build', 'en', 'dicttest')
LOCK = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', LOCK[k]['dir'])
TA_PROJ, TW_PROJ = 'utadtest', 'utwdtest'
TA_ARTS = ['translate/figs-metaphor', 'translate/figs-abstractnouns', 'translate/translate-bmoney']
TW_ARTS = ['kt/faith', 'kt/believe', 'names/abraham']
MARK = 'utnbuild-dictionary-prototype'          # written into Settings.xml; install/remove only touch projects carrying it

# ------------------------------------------------------------------ book names -> codes (from the ULT headers)
BOOKNAME = {}
for b in BOOKNUM:
    try: h = header(open(source_file(S('ult'), b), encoding='utf-8').read())
    except FileNotFoundError: h = {}
    for k in ('h', 'toc2'):
        if h.get(k): BOOKNAME[h[k]] = b
BOOKNAME.update({'Psalm': 'PSA', 'Isaiah': 'ISA', 'Jeremiah': 'JER', 'Ezekiel': 'EZK', '1 Chronicles': '1CH', '2 Chronicles': '2CH'})
NAMES_RE = '|'.join(sorted(map(re.escape, BOOKNAME), key=len, reverse=True))
CITE = re.compile(r'\b(' + NAMES_RE + r') (\d+):(\d+)([a-z]?)((?:[-–,]\s?\d+[a-z]?)*)(?: (ULT|UST))?')

def ref_xml(book, ch, v, text, version='ULT'):
    """KTOT style verse link: href BOOK.C.V (scrolls the Scripture windows)"""
    return f'<ref href="{book}.{int(ch)}.{int(v)}">{text}</ref>'

# ------------------------------------------------------------------ Markdown -> dictionary XML
class Conv:
    def __init__(self, own_proj, key_of):
        self.own, self.key_of = own_proj, key_of        # key_of(kind, path) -> (project, key) or None

    def inline(self, s):
        s = html.escape(s, quote=False)
        s = re.sub(r'&lt;(/?)(sup|sub)&gt;', r'<\1\2>', s)
        s = re.sub(r'&lt;br\s*/?&gt;', '<br/>', s)
        def link(m):
            text, url = m.group(1), html.unescape(m.group(2))
            mm = re.match(r'rc://[^/]*/tn/help/([a-z0-9]{3})/(\d+)/(\d+)', url)
            if mm:
                if mm.group(1) == 'obs': return text                      # Open Bible Stories: no target yet
                return ref_xml(mm.group(1).upper(), mm.group(2), mm.group(3), text)
            mm = re.match(r'rc://[^/]*/ta/man/([a-z]+)/([a-z0-9-]+)', url) or re.match(r'\.\./([a-z0-9-]+)/01\.md$', url)
            if mm:
                path = f'{mm.group(1)}/{mm.group(2)}' if mm.lastindex == 2 else f'{self.own_manual}/{mm.group(1)}'
                t = self.key_of('ta', path)
                slug = path.split('/')[1]
                shown = t[1] if text in (slug, re.sub(r'^(figs|grammar|translate|writing)-', '', slug)) else text
                return f'<ref href="prj:{t[0]},{html.escape(t[1])}">{shown}</ref>' if t else text
            mm = re.match(r'(?:rc://[^/]*/tw/dict/bible/|\.\./)([a-z]+)/([a-z0-9-]+?)(?:\.md)?$', url)
            if mm:
                t = self.key_of('tw', f'{mm.group(1)}/{mm.group(2)}')
                return f'<ref href="prj:{t[0]},{html.escape(t[1])}">{text}</ref>' if t else text
            if url.startswith('http'): return f'<ref href="{html.escape(url)}">{text}</ref>'
            return text
        s = re.sub(r'\[([^\]]+)\]\(([^)\s]+)\)', link, s)
        s = re.sub(r'\*\*(.+?)\*\*|__(.+?)__', lambda m: f'<strong>{m.group(1) or m.group(2)}</strong>', s)
        s = re.sub(r'(?<![\w*])\*(?!\s)(.+?)(?<!\s)\*(?![\w*])', r'<em>\1</em>', s)
        def cite(m):                                                       # plain-text citations "(Luke 7:41b ULT)"
            if '<ref' in s[max(0, m.start() - 40):m.start()] and '</ref>' not in s[max(0, m.start() - 40):m.start()]:
                return m.group(0)
            return ref_xml(BOOKNAME[m.group(1)], m.group(2), m.group(3), m.group(0))
        parts = re.split(r'(<ref [^>]*>.*?</ref>)', s)                     # never cite inside an existing link
        return ''.join(p if p.startswith('<ref ') else CITE.sub(cite, p) for p in parts)

    def blocks(self, md):
        out, para, lines = [], [], md.replace('\r\n', '\n').split('\n')
        def flush():
            if para: out.append('<p>' + self.inline(' '.join(x.strip() for x in para)) + '</p>'); para.clear()
        i = 0
        while i < len(lines):
            ln = lines[i]
            if not ln.strip(): flush(); i += 1; continue
            m = re.match(r'(#{1,6})\s+(.*)', ln)
            if m:
                flush(); lvl = min(len(m.group(1)), 4)
                out.append(f'<h{lvl}>{self.inline(m.group(2).strip())}</h{lvl}>'); i += 1; continue
            if ln.lstrip().startswith('>'):
                flush(); quote = []
                while i < len(lines) and lines[i].lstrip().startswith('>'):
                    quote.append(re.sub(r'^\s*(>\s?)+', '', lines[i])); i += 1
                paras = [p for p in re.split(r'\n\s*\n', '\n'.join(quote)) if p.strip()]
                out.append('<example>' + ''.join('<p>' + self.inline(' '.join(p.split('\n'))) + '</p>' for p in paras) + '</example>')
                continue
            if ln.lstrip().startswith('|'):
                flush(); rows = []
                while i < len(lines) and lines[i].lstrip().startswith('|'):
                    cells = [c.strip() for c in lines[i].strip().strip('|').split('|')]
                    if not all(re.fullmatch(r':?-{2,}:?', c) for c in cells): rows.append(cells)
                    i += 1
                t = ['<table>']
                for n, r in enumerate(rows):
                    tag = 'th' if n == 0 else 'td'
                    t.append('<tr>' + ''.join(f'<{tag}>{self.inline(c)}</{tag}>' for c in r) + '</tr>')
                out.append(''.join(t) + '</table>'); continue
            m = re.match(r'(\s*)([*-]|\d+\.)\s+(.*)', ln)
            if m:
                flush(); lvl = 1 + len(m.group(1).replace('\t', '    ')) // 2
                item = [m.group(3)]; i += 1
                while i < len(lines) and lines[i].strip() and not re.match(r'\s*([*-]|\d+\.)\s|\s*#|\s*>|\s*\|', lines[i]):
                    item.append(lines[i].strip()); i += 1
                num = m.group(2) if m.group(2)[0].isdigit() else ''
                out.append(f'<item level="{min(lvl, 3)}">{num + " " if num else ""}{self.inline(" ".join(item))}</item>'); continue
            para.append(ln.rstrip()); i += 1
            if ln.endswith('  '): flush()                                  # Markdown hard line break
        flush()
        return ''.join(out)

# ------------------------------------------------------------------ the two dictionaries
def ta_title(path): return open(os.path.join(S('ta'), path, 'title.md'), encoding='utf-8').read().strip()
def tw_full_title(path):
    first = open(os.path.join(S('tw'), 'bible', path + '.md'), encoding='utf-8').readline()
    return first.lstrip('#').strip()
def tw_title(path):                     # the entry key: first term of the title ("believe", "Abraham")
    return tw_full_title(path).split(',')[0].strip()

def key_of(kind, path):
    if kind == 'ta' and path in TA_ARTS: return (TA_PROJ, ta_title(path))
    if kind == 'tw' and path in TW_ARTS: return (TW_PROJ, tw_title(path))
    return None

def entry(key, body, subtitle=None):
    sub = f'<gloss>{html.escape(subtitle)}</gloss>' if subtitle else ''
    return f'<entry lemma="{html.escape(key)}"><form><span lang="en">{html.escape(key)}</span>{sub}</form><summary>{body}</summary></entry>'

LINKTEST_TW = [
    ('1 KTOT form, upper case', '<ref href="TIT.1.5">TIT.1.5</ref>'),
    ('2 KTOT form, mixed case', '<ref href="Tit.1.5">Tit.1.5</ref>'),
    ('3 chosen project: en_ult', '<ref href="prj:en_ult,TIT.1.5">prj:en_ult,TIT.1.5</ref>'),
    ('4 chosen project: en_ust', '<ref href="prj:en_ust,TIT.1.5">prj:en_ust,TIT.1.5</ref>'),
    ('5 open a window: en_ust', '<ref href="openwindow:prj=en_ust,TIT.1.5">openwindow:prj=en_ust,TIT.1.5</ref>'),
    ('6 UST verse bridge (DEU 19:2-3)', '<ref href="prj:en_ust,DEU.19.2">prj:en_ust,DEU.19.2</ref>'),
    ('7 Psalm title (verse 0)', '<ref href="PSA.3.0">PSA.3.0</ref>'),
    ('8 unreleased book (Isaiah 64:8)', '<ref href="ISA.64.8">ISA.64.8</ref>'),
    ('9 entry in this dictionary', f'<ref href="prj:{TW_PROJ},believe">prj:{TW_PROJ},believe</ref>'),
    ('10 entry in the tA dictionary', f'<ref href="prj:{TA_PROJ},Metaphor">prj:{TA_PROJ},Metaphor</ref>'),
    ('11 the tA dictionary itself', f'<ref href="prj:{TA_PROJ}">prj:{TA_PROJ}</ref>'),
    ('12 en_uta chapter (USFM project)', '<ref href="prj:en_uta,XXA.158.1">prj:en_uta,XXA.158.1</ref>'),
    ('13 web page', '<ref href="https://www.unfoldingword.org/">https://www.unfoldingword.org/</ref>'),
]

def linktest_entry(items, note):
    rows = ''.join(f'<item level="1">{html.escape(label)}: {x}</item>' for label, x in items)
    return entry('Link test', f'<p>{html.escape(note)}</p>{rows}')

def build_dict(proj, full, arts, conv, title_of, kind):
    entries = []
    for a in arts:
        conv.own_manual = a.split('/')[0]
        if kind == 'ta':
            md = open(os.path.join(S('ta'), a, '01.md'), encoding='utf-8').read()
            sub = open(os.path.join(S('ta'), a, 'sub-title.md'), encoding='utf-8').read().strip()
        else:
            md = open(os.path.join(S('tw'), 'bible', a + '.md'), encoding='utf-8').read()
            md = md.split('\n', 1)[1]                                      # the title is the entry key
            sub = tw_full_title(a) + ' (' + {'kt': 'Key Term', 'names': 'Name', 'other': 'Other Term'}[a.split('/')[0]] + ')'
        entries.append(entry(title_of(a), conv.blocks(md), sub))
    return entries

FILES_FROM_KTOT = ['BookNames.xml', 'CommentTags.xml', 'en.ldml']

def settings_xml(proj, full):
    return ('\ufeff<ScriptureText>\n  <Versification>4</Versification>\n  <Language>English</Language>\n'
            '  <LanguageIsoCode>en:::</LanguageIsoCode>\n  <Version>1.0</Version>\n  <TranslationInfo>XmlDictionary::</TranslationInfo>\n'
            '  <MinParatextVersion>9.2.0.0</MinParatextVersion>\n'
            f'  <FullName>{full}</FullName>\n  <Encoding>65001</Encoding>\n  <Editable>F</Editable>\n'
            f'  <Copyright>unfoldingWord (CC BY-SA 4.0) - {MARK}</Copyright>\n  <NormalizationForm>NFC</NormalizationForm>\n'
            f'  <Name>{proj}</Name>\n  <Guid>{hashlib.sha1((MARK + proj).encode()).hexdigest()}</Guid>\n'
            f'  <Naming PrePart="" PostPart="{proj}.SFM" BookNameForm="41MAT" />\n</ScriptureText>\n')

def xml_settings(full, short):
    return ('\ufeff<Settings>\n'
            f'  <XmlDictionaryFullName>{full}</XmlDictionaryFullName>\n  <XmlDictionaryEntryNodeName>entry</XmlDictionaryEntryNodeName>\n'
            '  <XmlDictionaryIndexFileName>index.xml</XmlDictionaryIndexFileName>\n  <XmlDictionaryKeyLanguage>English</XmlDictionaryKeyLanguage>\n'
            f'  <XmlDictionaryName>{short}</XmlDictionaryName>\n  <XmlDictionaryScriptureText>en_ult</XmlDictionaryScriptureText>\n'
            '  <XmlNavigationScheme>Dictionary</XmlNavigationScheme>\n  <XmlNavigationQuery>/entries/entry/@lemma</XmlNavigationQuery>\n'
            '  <XmlSchemaParents>entries</XmlSchemaParents>\n  <XmlSchemaFileName>utd.rng</XmlSchemaFileName>\n'
            "  <XmlSelectElementQuery>/entries/entry[@lemma='{0}']</XmlSelectElementQuery>\n</Settings>\n")

VIEWS = ('<XmlResourceViews>\n  <XmlResourceView>\n    <Name>Formatted</Name>\n    <CssFilename>utd.css</CssFilename>\n'
         '    <IsEdit>0</IsEdit>\n    <JsFilename></JsFilename>\n  </XmlResourceView>\n</XmlResourceViews>\n')
TEMPLATES = ("\ufeff<TemplateList>\n  <DictionaryTemplate>\n    <entry lemma='{0}'>\n      <form></form>\n      <summary></summary>\n"
             "    </entry>\n  </DictionaryTemplate>\n  <ReferenceTemplate>\n    <container>\n      <refs>{$list}</refs>\n    </container>\n"
             "    <item>\n      <ref href='{$book}.{$chapter}.{$verse}'>{$book} {$chapter}:{$verse}</ref>\n    </item>\n"
             "  </ReferenceTemplate>\n</TemplateList>\n")
CSS = """entries, summary, p, item, example, h1, h2, h3, h4, form { font-family: "Charis SIL", "Segoe UI", sans-serif; }
entry { display: block; margin-bottom: 1.5em; }
form { display: block; font-size: 18pt; font-weight: bold; color: #1f3a93; border-bottom: 1px solid #c8cde0; margin-bottom: 0.4em; }
form gloss { display: block; font-size: 10pt; font-weight: normal; font-style: italic; color: #666; }
summary { display: block; font-size: 12pt; line-height: 1.45; }
p { display: block; margin: 0.4em 0; }
h1, h2, h3, h4 { display: block; font-weight: bold; color: #1f3a93; margin: 0.9em 0 0.3em; }
h1 { font-size: 15pt; } h2 { font-size: 14pt; } h3 { font-size: 13pt; } h4 { font-size: 12pt; font-style: italic; }
item { display: block; margin: 0.15em 0 0.15em 1.2em; text-indent: -0.9em; }
item:before { content: "\\2022  "; color: #1f3a93; }
item[level="2"] { margin-left: 2.4em; } item[level="3"] { margin-left: 3.6em; }
example { display: block; margin: 0.5em 0 0.5em 1.5em; padding: 0.2em 0.8em; border-left: 3px solid #9fb3e0; background: #f4f6fb; }
strong { font-weight: bold; } em { font-style: italic; }
ref { color: #0645ad; text-decoration: underline; cursor: pointer; }
table { border-collapse: collapse; margin: 0.5em 0; display: table; } tr { display: table-row; }
td, th { display: table-cell; border: 1px solid #999; padding: 0.15em 0.5em; } th { font-weight: bold; background: #eef1f8; }
sup { vertical-align: super; font-size: 70%; }
"""

def xxf_usfm():
    B = chr(92)
    links = [
        ('a dictionary entry, comma form', f'prj:{TA_PROJ},Metaphor'),
        ('b dictionary entry, space form', f'prj:{TA_PROJ} Metaphor'),
        ('c dictionary project only', f'prj:{TA_PROJ}'),
        ('d tW entry', f'prj:{TW_PROJ},faith'),
        ('e en_ult verse', 'prj:en_ult TIT 1:5'),
        ('f en_ust verse', 'prj:en_ust TIT 1:5'),
        ('g en_ust verse inside a bridge', 'prj:en_ust DEU 19:2'),
        ('h en_ult Psalm title', 'prj:en_ult PSA 3:0'),
        ('i en_ult 2CO 13:14 (not in ULT)', 'prj:en_ult 2CO 13:14'),
        ('j en_ult front matter', 'prj:en_ult FRT 1:0'),
        # USFM 3 anchors (link-id). Targets: XXF chapter 2 (this project) and en_uta XXE chapter 2 (another project)
        ('k anchor, this project', '#utd-anchor-here'),
        ('l anchor, this project named', 'prj:en_utq #utd-anchor-here'),
        ('m anchor, other project (spec form)', 'prj:en_uta #utd-anchor-there'),
        ('n anchor, other project, no space', 'prj:en_uta#utd-anchor-there'),
        ('o anchor wrapping text, other project', 'prj:en_uta #utd-anchor-text'),
        ('p anchor with book, other project', 'prj:en_uta XXE #utd-anchor-there'),
        ('q dotted verse form (seen on support.bible)', 'prj:en_ult.TIT.1.5'),
    ]
    out = [f'{B}id XXF Link test for the dictionary prototype (temporary; remove with dict_prototype.py remove)',
           f'{B}usfm 3.0', f'{B}h Link test', f'{B}mt1 Link test', f'{B}c 1', f'{B}p']
    for n, (label, href) in enumerate(links, 1):
        out.append(f'{B}v {n} {label}: {B}jmp {href}|link-href="{href}"{B}jmp*')
    out += [f'{B}c 2', f'{B}p'] + [f'{B}v {n} (filler, so a jump is visible)' for n in range(1, 30)]
    out += [f'{B}s1 Anchor target here', f'{B}p', f'{B}v 30 {B}jmp |link-id="utd-anchor-here"{B}jmp*'
            f'If link k or l worked, the view jumped to this verse (XXF 2:30).']
    return '\n'.join(out) + '\n'

def xxe_usfm():
    """temporary target book in en_uta for the cross-project anchor tests (m-p)"""
    B = chr(92)
    out = [f'{B}id XXE Anchor targets for the dictionary prototype link test (temporary; remove with dict_prototype.py remove)',
           f'{B}usfm 3.0', f'{B}h Anchor test', f'{B}mt1 Anchor test', f'{B}c 1', f'{B}p']
    out += [f'{B}v {n} (filler, so a jump is visible)' for n in range(1, 30)]
    out += [f'{B}c 2', f'{B}s1 Anchor targets', f'{B}p',
            f'{B}v 1 {B}jmp |link-id="utd-anchor-there"{B}jmp*Empty anchor (links m, n, p) is at the start of en_uta XXE 2:1.',
            f'{B}p', f'{B}v 2 {B}jmp this text is the anchor|link-id="utd-anchor-text"{B}jmp* (link o lands on XXE 2:2).']
    return '\n'.join(out) + '\n'

def build():
    shutil.rmtree(OUT, ignore_errors=True)
    for proj, full, short, arts, kind, title_of, test in (
            (TA_PROJ, 'uW Translation Academy (dictionary TEST)', 'tA test', TA_ARTS, 'ta', ta_title,
             [('1 entry in this dictionary', f'<ref href="prj:{TA_PROJ},Biblical Money">prj:{TA_PROJ},Biblical Money</ref>'),
              ('2 entry in the tW dictionary', f'<ref href="prj:{TW_PROJ},faith">prj:{TW_PROJ},faith</ref>'),
              ('3 verse, KTOT form', '<ref href="LUK.7.41">LUK.7.41</ref>')]),
            (TW_PROJ, 'uW Translation Words (dictionary TEST)', 'tW test', TW_ARTS, 'tw', tw_title, LINKTEST_TW)):
        d = os.path.join(OUT, proj); os.makedirs(d)
        conv = Conv(proj, key_of)
        entries = build_dict(proj, full, arts, conv, title_of, kind)
        entries.append(linktest_entry(test, 'Click each link and note what happens (scrolls / opens / nothing / error).'))
        xml = '\ufeff<?xml version="1.0" encoding="utf-8"?><entries>' + ''.join(entries) + '</entries>'
        from xml.dom import minidom; minidom.parseString(xml.lstrip('\ufeff').encode('utf-8'))   # well-formed
        keys = re.findall(r'<entry lemma="([^"]*)"', xml)
        assert len(keys) == len(set(keys)), keys
        w = lambda fn, s: open(os.path.join(d, fn), 'w', encoding='utf-8', newline='\r\n').write(s)
        w(f'{proj}.xml', xml)
        w('index.xml', '\ufeff<entries>\n' + ''.join(f'  <entry>{k}</entry>\n' for k in keys) + '</entries>\n')
        w('Settings.xml', settings_xml(proj, full)); w('XmlProjectSettings.xml', xml_settings(full, short))
        w('ViewSettings.xml', VIEWS); w('Templates.xml', TEMPLATES); w('utd.css', CSS)
        w('DictionaryAddTemplate.xml', "<entry lemma={0}>\n   <form></form>\n   <summary></summary>\n</entry>\n")
        for fn in FILES_FROM_KTOT: shutil.copyfile(os.path.join(PT, 'KTOTxml', fn), os.path.join(d, fn))
        print(f'{proj}: {len(keys)} entries: {keys}')
    open(os.path.join(OUT, '99XXFen_utq.SFM'), 'w', encoding='utf-8', newline='\r\n').write(xxf_usfm())
    open(os.path.join(OUT, '98XXEen_uta.SFM'), 'w', encoding='utf-8', newline='\r\n').write(xxe_usfm())
    print('XXF link-test book for en_utq ->', os.path.join(OUT, '99XXFen_utq.SFM'))

def paratext_running():
    return 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()

def set_bit(settings_path, index, on):
    raw = open(settings_path, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
    m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s); bits = list(m.group(1))
    bits[index - 1] = '1' if on else '0'
    s = s.replace(m.group(0), '<BooksPresent>' + ''.join(bits) + '</BooksPresent>')
    open(settings_path, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))

def install():
    if paratext_running(): print('REFUSED: close Paratext first.'); return 1
    for proj in (TA_PROJ, TW_PROJ):
        dst = os.path.join(PT, proj)
        if os.path.exists(dst) and MARK not in open(os.path.join(dst, 'Settings.xml'), encoding='utf-8-sig').read():
            print(f'REFUSED: {dst} exists and is not a prototype project.'); return 1
        shutil.rmtree(dst, ignore_errors=True); shutil.copytree(os.path.join(OUT, proj), dst)
        print('created', dst)
    utq = os.path.join(PT, 'en_utq'); fn = '99XXFen_utq.SFM'
    if os.path.exists(os.path.join(utq, fn)) and 'dict_prototype' not in open(os.path.join(utq, fn), encoding='utf-8').read():
        print('REFUSED: en_utq already has an XXF book that is not the link test.'); return 1
    bak = os.path.join(ROOT, 'backups', 'en_utq', datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '-xxf')
    os.makedirs(bak); shutil.copy2(os.path.join(utq, 'Settings.xml'), bak)
    shutil.copyfile(os.path.join(OUT, fn), os.path.join(utq, fn)); set_bit(os.path.join(utq, 'Settings.xml'), 98, True)
    print('added XXF to en_utq (Settings backup:', bak + ')')
    uta = os.path.join(PT, 'en_uta'); fe = '98XXEen_uta.SFM'
    if os.path.exists(os.path.join(uta, fe)) and 'dict_prototype' not in open(os.path.join(uta, fe), encoding='utf-8').read():
        print('REFUSED: en_uta already has an XXE book that is not the anchor test.'); return 1
    bak2 = os.path.join(ROOT, 'backups', 'en_uta', datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '-xxe')
    os.makedirs(bak2, exist_ok=True); shutil.copy2(os.path.join(uta, 'Settings.xml'), bak2)
    shutil.copyfile(os.path.join(OUT, fe), os.path.join(uta, fe)); set_bit(os.path.join(uta, 'Settings.xml'), 97, True)
    print('added XXE to en_uta (Settings backup:', bak2 + ')')
    return 0

def remove():
    if paratext_running(): print('REFUSED: close Paratext first.'); return 1
    for proj in (TA_PROJ, TW_PROJ):
        dst = os.path.join(PT, proj)
        if os.path.exists(dst):
            if MARK not in open(os.path.join(dst, 'Settings.xml'), encoding='utf-8-sig').read():
                print(f'REFUSED: {dst} is not a prototype project.'); return 1
            shutil.rmtree(dst); print('removed', dst)
    utq = os.path.join(PT, 'en_utq'); fn = os.path.join(utq, '99XXFen_utq.SFM')
    if os.path.exists(fn) and 'dict_prototype' in open(fn, encoding='utf-8').read():
        os.remove(fn); set_bit(os.path.join(utq, 'Settings.xml'), 98, False); print('removed XXF from en_utq')
    uta = os.path.join(PT, 'en_uta'); fe = os.path.join(uta, '98XXEen_uta.SFM')
    if os.path.exists(fe) and 'dict_prototype' in open(fe, encoding='utf-8').read():
        os.remove(fe); set_bit(os.path.join(uta, 'Settings.xml'), 97, False); print('removed XXE from en_uta')
    return 0

if __name__ == '__main__':
    cmd = sys.argv[1:2]
    sys.exit(install() if cmd == ['install'] else remove() if cmd == ['remove'] else build() or 0)

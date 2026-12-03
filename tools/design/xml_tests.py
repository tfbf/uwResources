"""Two probes for translatable child projects (local, unregistered; nothing here is used by the real builds).

  python -I -X utf8 design/xml_tests.py build
  python -I -X utf8 design/xml_tests.py install xrtest      # Paratext closed; one new project per Paratext start
  python -I -X utf8 design/xml_tests.py install utwdedit
  python -I -X utf8 design/xml_tests.py diff utwdedit       # after editing in Paratext: what did the editor save?
  python -I -X utf8 design/xml_tests.py diff xrtest
  python -I -X utf8 design/xml_tests.py remove xrtest|utwdedit

xrtest   - XML project of type XmlResource with BCV (book-chapter-verse) navigation, the second kind of XML project
           Paratext 9.5 supports (Paratext.XmlResource.XmlNavigationScheme = Unknown | BCV | Dictionary).
           Read from Paratext.exe: in BCV mode the window loads one XML file per book (<book part>.xml), and with
           XmlBCVUsx=T finds the chapter as USX 3 milestones (//book[@code], //chapter[@sid] … <chapter eid>), then
           scrolls to the element <XmlBCVVerseNodeName> whose <XmlBCVVerseIdAttributeName> equals the verse number.
           Content: Titus from en_tq (questions and answers under each verse), editable, with an Edit view.
utwdedit - the en_utw_d dictionary with Editable=T and an Edit view (as KTOTxml has)."""
import csv, datetime, difflib, hashlib, html, json, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = 'C:/My Paratext 9 Projects'
OUT = os.path.join(ROOT, 'build', 'en', 'xmltests')
MARK = 'utnbuild xml_tests probe'
LOCK = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))

def settings(name, full, kind):
    guid = hashlib.sha1(('xml_tests:' + name).encode()).hexdigest()
    return ('\ufeff<ScriptureText>\n  <Versification>4</Versification>\n  <Language>English</Language>\n'
            '  <LanguageIsoCode>en:::</LanguageIsoCode>\n  <Version>1.0</Version>\n'
            f'  <TranslationInfo>{kind}::</TranslationInfo>\n  <MinParatextVersion>9.2.0.0</MinParatextVersion>\n'
            f'  <FullName>{full}</FullName>\n  <Encoding>65001</Encoding>\n  <Editable>T</Editable>\n'
            f'  <Copyright>{MARK}</Copyright>\n  <NormalizationForm>NFC</NormalizationForm>\n'
            f'  <Name>{name}</Name>\n  <Guid>{guid}</Guid>\n'
            f'  <Naming PrePart="" PostPart="{name}.SFM" BookNameForm="41MAT" />\n</ScriptureText>\n')

def views(css, edit_css):
    return ('<XmlResourceViews>\n'
            f'  <XmlResourceView>\n    <Name>Formatted</Name>\n    <CssFilename>{css}</CssFilename>\n    <IsEdit>0</IsEdit>\n    <JsFilename></JsFilename>\n  </XmlResourceView>\n'
            f'  <XmlResourceView>\n    <Name>Edit</Name>\n    <CssFilename>{edit_css}</CssFilename>\n    <IsEdit>1</IsEdit>\n    <JsFilename></JsFilename>\n  </XmlResourceView>\n'
            '</XmlResourceViews>\n')

USX_CSS = """body, para, .p, .q1, .m { font-family: "Charis SIL", "Segoe UI", sans-serif; font-size: 12pt; }
para, .p, .m, .q1, .s1, .mt1, .h { display: block; margin: 0.35em 0; }
.mt1 { font-size: 18pt; font-weight: bold; color: #1f3a93; }
.s1 { font-size: 13pt; font-weight: bold; color: #1f3a93; margin-top: 0.8em; }
chapter, .c { display: block; font-size: 16pt; font-weight: bold; color: #1f3a93; margin-top: 1em; }
chapter:before, .c:before { content: "Chapter " attr(number); }
verse, .v { font-weight: bold; color: #b03030; }
verse:before, .v:before { content: attr(number) " "; }
char.bd, .bd { font-weight: bold; color: #1f3a93; }
.q1 { margin-left: 1.5em; }
"""
EDIT_EXTRA = "\n/* Edit view */\nbody { background: #fffdf3; }\n"

def xrtest(d):
    """Every book of eng.vrs (Paratext 9.5 crashes in XmlScrTextUtility when the current book is missing):
    translation questions (bold) and answers (indented) under each verse; books without tQ get empty verses."""
    sys.path.insert(0, os.path.join(ROOT, 'tool'))
    from utnbuild.pipeline import BOOKNUM, paratext_file_num, versification
    bits = ['0'] * 123
    for book in BOOKNUM:
        bits[BOOKNUM[book] - 1] = '1'
        vrs = dict(enumerate(versification(os.path.join(PT, 'eng.vrs'), book), 1))
        tsv = os.path.join(ROOT, 'sources', LOCK['tq']['dir'], f'tq_{book}.tsv')
        rows = list(csv.reader(open(tsv, encoding='utf-8'), delimiter='\t', quoting=csv.QUOTE_NONE))[1:] if os.path.exists(tsv) else []
        w(d, f'{paratext_file_num(book)}{book}.xml', usx_book(book, vrs, rows))
    w(d, 'Settings.xml', settings('xrtest', 'XML project test (BCV, translation questions)', 'XmlResource')
      .replace('</ScriptureText>', '  <BooksPresent>' + ''.join(bits) + '</BooksPresent>' + chr(10) + '</ScriptureText>'))
    w(d, 'XmlProjectSettings.xml', '﻿<Settings>\n  <XmlDictionaryFullName>XML project test (BCV, translation questions)</XmlDictionaryFullName>\n'
      '  <XmlNavigationScheme>BCV</XmlNavigationScheme>\n  <XmlBCVIsUsx>T</XmlBCVIsUsx>\n'
      '  <XmlBCVVerseNodeName>verse</XmlBCVVerseNodeName>\n  <XmlBCVVerseIdAttributeName>number</XmlBCVVerseIdAttributeName>\n'
      '</Settings>\n')
    w(d, 'ViewSettings.xml', views('xr.css', 'xr-edit.css'))
    w(d, 'xr.css', USX_CSS); w(d, 'xr-edit.css', USX_CSS + EDIT_EXTRA)

def usx_book(book, vrs, rows):
    by = {}
    for r in rows:
        m = re.match(r'(\d+):(\d+)', r[0])
        if m: by.setdefault((int(m.group(1)), int(m.group(2))), []).append((r[5], r[6]))
    e = lambda s: html.escape(s, quote=False)
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<usx version="3.0">',
           f'<book code="{book}" style="id">XML project test (BCV) - Translation Questions</book>',
           f'<para style="h">{book}</para>', f'<para style="mt1">{book}: Translation Questions (XML test)</para>']
    for c, nv in vrs.items():
        out.append(f'<chapter number="{c}" style="c" sid="{book} {c}"/>')
        for v in range(1, nv + 1):
            qs = by.get((c, v), [])
            first = f'<verse number="{v}" style="v" sid="{book} {c}:{v}"/>'
            end = f'<verse eid="{book} {c}:{v}"/>'
            if not qs:
                out.append(f'<para style="m">{first}{end}</para>')
            for i, (q, a) in enumerate(qs):
                out.append(f'<para style="p">{first if i == 0 else ""}<char style="bd">{e(q)}</char></para>')
                out.append(f'<para style="q1">{e(a)}{end if i == len(qs) - 1 else ""}</para>')
        out.append(f'<chapter eid="{book} {c}"/>')
    out.append('</usx>')
    xml = '\n'.join(out) + '\n'
    from xml.dom import minidom; minidom.parseString(xml.encode('utf-8'))
    return xml

def utwdedit(d):
    src = os.path.join(ROOT, 'build', 'en', 'en_utw_d')
    xml = open(os.path.join(src, 'en_utw_d.xml'), encoding='utf-8-sig').read()
    w(d, 'utwdedit.xml', xml); shutil.copyfile(os.path.join(src, 'index.xml'), os.path.join(d, 'index.xml'))
    w(d, 'Settings.xml', settings('utwdedit', 'tW dictionary editing test', 'XmlDictionary'))
    xs = open(os.path.join(src, 'XmlProjectSettings.xml'), encoding='utf-8-sig').read()
    w(d, 'XmlProjectSettings.xml', xs.replace('unfoldingWord® Translation Words (dictionary)', 'tW dictionary editing test'))
    w(d, 'ViewSettings.xml', views('utd.css', 'utd-edit.css'))
    css = open(os.path.join(ROOT, 'paratext', 'utd.css'), encoding='utf-8').read()
    w(d, 'utd.css', css); w(d, 'utd-edit.css', css + EDIT_EXTRA)
    for fn in ('Templates.xml', 'DictionaryAddTemplate.xml'): shutil.copyfile(os.path.join(src, fn), os.path.join(d, fn))

def w(d, fn, s):
    with open(os.path.join(d, fn), 'w', encoding='utf-8', newline='\r\n') as f: f.write(s)

PROBES = {'xrtest': xrtest, 'utwdedit': utwdedit}
DATA = {'xrtest': '57TIT.xml', 'utwdedit': 'utwdedit.xml'}           # diff looks at Titus

def build():
    for name, fn in PROBES.items():
        d = os.path.join(OUT, name); shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        fn(d)
        for f in ('BookNames.xml', 'CommentTags.xml', 'en.ldml'):
            shutil.copyfile(os.path.join(PT, 'en_uta', f), os.path.join(d, f))
        shutil.copyfile(os.path.join(d, DATA[name]), os.path.join(OUT, name + '.original.xml'))   # snapshot for diff
        print('built', d)

def running():
    return 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()

def install(name):
    if running(): print('REFUSED: close Paratext first.'); return 1
    dst = os.path.join(PT, name)
    if os.path.exists(dst): print(f'REFUSED: {dst} exists (remove it first).'); return 1
    shutil.copytree(os.path.join(OUT, name), dst); print('created', dst); return 0

def remove(name):
    if running(): print('REFUSED: close Paratext first.'); return 1
    dst = os.path.join(PT, name)
    if os.path.exists(dst):
        if MARK not in open(os.path.join(dst, 'Settings.xml'), encoding='utf-8-sig').read():
            print(f'REFUSED: {dst} is not a probe project.'); return 1
        shutil.rmtree(dst); print('removed', dst)
    return 0

def diff(name):
    a = open(os.path.join(OUT, name + '.original.xml'), encoding='utf-8-sig').read()
    b = open(os.path.join(PT, name, DATA[name]), encoding='utf-8-sig').read()
    if a == b: print('no change'); return 0
    split = lambda s: re.sub(r'(<entry |<para |<chapter |<verse )', r'\n\1', s).split('\n')
    for line in difflib.unified_diff(split(a), split(b), 'built', 'saved by Paratext', n=0, lineterm=''):
        print(line[:400])
    return 0

if __name__ == '__main__':
    cmd, arg = (sys.argv[1:] + [None, None])[:2]
    sys.exit({'build': lambda: build() or 0, 'install': lambda: install(arg), 'remove': lambda: remove(arg),
              'diff': lambda: diff(arg)}.get(cmd, lambda: print(__doc__) or 2)())

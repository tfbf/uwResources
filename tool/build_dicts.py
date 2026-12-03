"""Build tA and tW as Paratext XML dictionary projects (en_uta_d, en_utw_d).

  python -I -X utf8 tool/build_dicts.py            # build + validate both -> build/en/<project>/, reports/en/<tag>/dict_report.md
  python -I -X utf8 tool/build_dicts.py install    # copy a PASSED build into Paratext (Paratext closed)

Both dictionaries are built together, because they link to each other. Entry keys: rules/dict_keys.tsv
(permanent; written only when the build passes) and rules/dict_key_overrides.toml (qualifiers for clashes).
Checks QD1-QD5: see tool/utnbuild/dictionary.py."""
import collections, datetime, glob, hashlib, html, json, os, re, shutil, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context, BOOKNUM, source_file, versification
from utnbuild.bible import split_verses, header
from utnbuild import articles, dictionary, typography
from utnbuild.install import paratext_running, _sha
from build_articles import load_articles

MARK = 'utnbuild XML dictionary'
MANAGED = ['XmlProjectSettings.xml', 'ViewSettings.xml', 'Templates.xml', 'DictionaryAddTemplate.xml', 'utd.css', 'index.xml']
FIRST_ONLY = ['Settings.xml', 'BookNames.xml', 'CommentTags.xml', 'en.ldml']      # Paratext owns these after creation

def verses_and_names(ctx):
    ult, ust, names = {}, {}, {}
    for book in BOOKNUM:
        try:
            t = open(source_file(ctx.S('ult'), book), encoding='utf-8').read()
        except FileNotFoundError:
            continue
        ult[book] = set(split_verses(t)[0])
        h = header(t)
        for k in ('h', 'toc2'):
            if h.get(k): names[h[k]] = book
        try:
            v, b = split_verses(open(source_file(ctx.S('ust'), book), encoding='utf-8').read())
            ust[book] = (set(v), b)
        except FileNotFoundError:
            pass
    # names of books not (yet) in the ULT, so citations of them are recognised (and left as plain text)
    names.update({'Psalm': 'PSA', '1 Chronicles': '1CH', '2 Chronicles': '2CH', 'Isaiah': 'ISA',
                  'Jeremiah': 'JER', 'Ezekiel': 'EZK', 'Song of Solomon': 'SNG'})
    vrs_path = os.path.join(os.path.dirname(cfg_paratext_root(ctx)), 'eng.vrs')
    vrs = {}
    for book in BOOKNUM:
        if book not in ult:
            vrs[book] = {(c, v) for c, n in enumerate(versification(vrs_path, book), 1) for v in range(1, n + 1)}
    return dictionary.Verses(ult, ust, names, vrs)

def cfg_paratext_root(ctx):
    return ctx.cfg['project']['paratext']

def settings_xml(d):
    guid = hashlib.sha1(('utnbuild-dict:' + d['project']).encode()).hexdigest()
    return ('﻿<ScriptureText>\n  <Versification>4</Versification>\n  <Language>English</Language>\n'
            '  <LanguageIsoCode>en:::</LanguageIsoCode>\n  <Version>1.0</Version>\n  <TranslationInfo>XmlDictionary::</TranslationInfo>\n'
            '  <MinParatextVersion>9.2.0.0</MinParatextVersion>\n'
            f'  <FullName>{html.escape(d["full_name"])}</FullName>\n  <Encoding>65001</Encoding>\n  <Editable>F</Editable>\n'
            f'  <Copyright>unfoldingWord® (CC BY-SA 4.0). {MARK}</Copyright>\n  <NormalizationForm>NFC</NormalizationForm>\n'
            f'  <Name>{d["project"]}</Name>\n  <Guid>{guid}</Guid>\n'
            f'  <Naming PrePart="" PostPart="{d["project"]}.SFM" BookNameForm="41MAT" />\n</ScriptureText>\n')

def xml_settings(d):
    return ('﻿<Settings>\n'
            f'  <XmlDictionaryFullName>{html.escape(d["full_name"])}</XmlDictionaryFullName>\n'
            '  <XmlDictionaryEntryNodeName>entry</XmlDictionaryEntryNodeName>\n'
            '  <XmlDictionaryIndexFileName>index.xml</XmlDictionaryIndexFileName>\n  <XmlDictionaryKeyLanguage>English</XmlDictionaryKeyLanguage>\n'
            f'  <XmlDictionaryName>{html.escape(d["short_title"])}</XmlDictionaryName>\n  <XmlDictionaryScriptureText>en_ult</XmlDictionaryScriptureText>\n'
            '  <XmlNavigationScheme>Dictionary</XmlNavigationScheme>\n  <XmlNavigationQuery>/entries/entry/@lemma</XmlNavigationQuery>\n'
            '  <XmlSchemaParents>entries</XmlSchemaParents>\n  <XmlSchemaFileName>utd.rng</XmlSchemaFileName>\n'
            "  <XmlSelectElementQuery>/entries/entry[@lemma='{0}']</XmlSelectElementQuery>\n</Settings>\n")

VIEWS = ('<XmlResourceViews>\n  <XmlResourceView>\n    <Name>Formatted</Name>\n    <CssFilename>utd.css</CssFilename>\n'
         '    <IsEdit>0</IsEdit>\n    <JsFilename></JsFilename>\n  </XmlResourceView>\n</XmlResourceViews>\n')
TEMPLATES = ("﻿<TemplateList>\n  <DictionaryTemplate>\n    <entry lemma='{0}'>\n      <form></form>\n      <summary></summary>\n"
             "    </entry>\n  </DictionaryTemplate>\n  <ReferenceTemplate>\n    <container>\n      <refs>{$list}</refs>\n    </container>\n"
             "    <item>\n      <ref href='{$book}.{$chapter}.{$verse}'>{$book} {$chapter}:{$verse}</ref>\n    </item>\n"
             "  </ReferenceTemplate>\n</TemplateList>\n")
ADD_TEMPLATE = "<entry lemma={0}>\n   <form></form>\n   <summary></summary>\n</entry>\n"

def main(argv):
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    dcfg = cfg['dicts']
    out_of = {c: os.path.join(ROOT, 'build', 'en', dcfg[c]['project']) for c in ('ta', 'tw')}
    if argv[:1] == ['install']:
        for c in ('ta', 'tw'):
            new = not os.path.exists(dcfg[c]['paratext'])
            if not install(dcfg[c], out_of[c]): return 1
            # Paratext sets up version control for a new project when it starts. Two new dictionaries at once
            # failed with "Operating system seems to have locked a file" (Paratext 9.5), so create one per start.
            if new and c == 'ta' and not os.path.exists(dcfg['tw']['paratext']):
                print(f'{dcfg[c]["project"]} is new: open Paratext once (so it can set the project up), close it, '
                      f'and run install again for {dcfg["tw"]["project"]}.')
                return 0
        return 0

    ctx = Context(cfg, ROOT)
    upstream, ta_arts, tw_arts, ta_probs, tw_probs, fix_fail = load_articles(ctx)
    arts_of = {'ta': ta_arts, 'tw': tw_arts}
    tag = ctx.lock['tw']['tag']
    keys_path = os.path.join(ROOT, 'rules', 'dict_keys.tsv')
    registry = dictionary.load_keys(keys_path)
    overrides = tomllib.load(open(os.path.join(ROOT, 'rules', 'dict_key_overrides.toml'), 'rb'))
    fail, warn, new, retired = list(fix_fail), [], {}, {}
    for c in ('ta', 'tw'):
        new[c], retired[c], p = dictionary.assign_keys(arts_of[c], c, registry, overrides.get(c, {}), tag)
        fail += p
    if fail:                                                     # keys must be settled before anything is rendered
        for x in fail: print('  FAIL', x)
        print('FAILED: fix the keys (rules/dict_key_overrides.toml); nothing was written'); return 1
    keys = {c: {k: r['key'] for (cc, k), r in registry.items() if cc == c and r['status'] == 'active'} for c in ('ta', 'tw')}
    proj = {c: dcfg[c]['project'] for c in ('ta', 'tw')}
    chapter_reg = articles.load_registry(os.path.join(ROOT, 'rules', 'article_chapters.tsv'))
    base = articles.Links(chapter_reg, cfg, {(a.coll, a.key): a.title for a in ta_arts + tw_arts}, upstream)
    links = dictionary.DictLinks(base, {(a.coll, a.key) for a in ta_arts + tw_arts})
    verses = verses_and_names(ctx)
    rules = typography.load(ROOT)

    def href_of(h, problems):
        m = re.fullmatch(r'dict:(ta|tw):(.+)', h)
        if m:
            k = keys[m.group(1)].get(m.group(2))
            if k: return f'prj:{proj[m.group(1)]},{k}'
            problems.append(f'QD2 link to {m.group(1)}:{m.group(2)}, which has no key'); return None
        if h.startswith('verse:'): return h[6:]
        if re.match(r'https?://', h): return h
        problems.append(f'QD2 unexpected link target {h!r}'); return None

    def render(c):
        problems, stats, entries = [], collections.Counter(), []
        for a in arts_of[c]:
            x, _ = dictionary.entry_xml(a, keys[c][a.key], links, problems, verses, stats, rules,
                                        lambda h: href_of(h, problems))
            entries.append((keys[c][a.key], x))
        entries.sort(key=lambda e: (e[0].casefold(), e[0]))
        xml = '﻿<?xml version="1.0" encoding="utf-8"?>\n<entries>\n' + '\n'.join(x for _, x in entries) + '\n</entries>\n'
        index = '﻿<entries>\n' + ''.join(f'  <entry>{html.escape(k)}</entry>\n' for k, _ in entries) + '</entries>\n'
        return xml, index, problems, stats

    def link_text_for(a):
        conv = articles.Converter(links, a.coll, a.group, a.slug, [])
        def f(text, target):
            r = conv._resolve_target(target)
            return articles.link_display(links, r, text) if r else text
        return f

    files, stats_of, passed = {}, {}, True
    keys_of_dict = {proj[c]: set(keys[c].values()) for c in ('ta', 'tw')}
    for c in ('ta', 'tw'):
        xml, index, problems, stats = render(c)
        xml2, _, _, _ = render(c)
        stats_of[c] = stats
        f, w = dictionary.validate(xml, index, arts_of[c], keys[c], c, keys_of_dict, verses, ctx.titles.rc, link_text_for)
        if xml != xml2: f.append(f'Q10 {c}: two builds differ')
        f += [p for p in problems if p.startswith('QD') or ('not found' in p and not p.startswith('UPSTREAM'))]
        w += sorted(set(p for p in problems if p.startswith(('WARN', 'UPSTREAM'))))
        fail += f; warn += w
        d = out_of[c]; shutil.rmtree(d, ignore_errors=True); os.makedirs(d)
        def wr(fn, s):
            with open(os.path.join(d, fn), 'w', encoding='utf-8', newline='\r\n') as fh: fh.write(s)
        wr(f'{proj[c]}.xml', xml); wr('index.xml', index)
        wr('Settings.xml', settings_xml(dcfg[c])); wr('XmlProjectSettings.xml', xml_settings(dcfg[c]))
        wr('ViewSettings.xml', VIEWS); wr('Templates.xml', TEMPLATES); wr('DictionaryAddTemplate.xml', ADD_TEMPLATE)
        shutil.copyfile(os.path.join(ROOT, 'paratext', 'utd.css'), os.path.join(d, 'utd.css'))
        for fn in ('BookNames.xml', 'CommentTags.xml', 'en.ldml'):
            shutil.copyfile(os.path.join(cfg['ta']['paratext'], fn), os.path.join(d, fn))
        files[c] = {fn: _sha(os.path.join(d, fn)) for fn in os.listdir(d)}
    passed = not fail
    for c in ('ta', 'tw'):
        json.dump(dict(passed=passed, files=files[c], data=f'{proj[c]}.xml'),
                  open(os.path.join(out_of[c], 'build_state.json'), 'w', encoding='utf-8'), indent=1)
    if passed: dictionary.save_keys(keys_path, registry)

    rep_dir = os.path.join(ROOT, 'reports', 'en', tag); os.makedirs(rep_dir, exist_ok=True)
    rep_p = os.path.join(rep_dir, 'dict_report.md')
    with open(rep_p, 'w', encoding='utf-8') as fh:
        fh.write(f'# Dictionary build: {proj["ta"]}, {proj["tw"]} ({tag})\n\nResult: **{"PASSED" if passed else "FAILED"}**\n\n')
        fh.write('| | Entries | New keys | Retired | Verse links | Citations (ULT) | UST links | Other versions (plain) | OBS (plain) | No verse (plain) |\n'
                 '|---|---|---|---|---|---|---|---|---|---|\n')
        for c in ('ta', 'tw'):
            s = stats_of[c]
            fh.write(f'| {proj[c]} | {len(keys[c])} | {len(new[c])} | {len(retired[c])} | {s["verse_links"]} | {s["citations"]} | '
                     f'{s["ust_links"]} | {s["other_version"]} | {s["obs"]} | {s["no_target"]} |\n')
        fh.write('\n## Failures\n\n' + ('\n'.join('- ' + x for x in fail) or 'none'))
        fh.write('\n\n## Warnings\n\n' + ('\n'.join('- ' + x for x in warn) or 'none') + '\n')
    for c in ('ta', 'tw'):
        s = stats_of[c]
        print(f'{proj[c]}: {len(keys[c])} entries ({len(new[c])} new keys, {len(retired[c])} retired); links: {s["verse_links"]} verse, '
              f'{s["citations"]} citations, {s["ust_links"]} UST; plain: {s["obs"]} OBS, {s["other_version"]} other versions, {s["no_target"]} no verse')
    print(f'{"PASSED" if passed else "FAILED"}: {len(fail)} failures, {len(warn)} warnings')
    for x in fail[:25]: print('  FAIL', x)
    print('Report:', rep_p)
    return 0 if passed else 1

def install(d, build_dir):
    """Paratext closed; build PASSED and unchanged; the installed data file unchanged since our last install;
    backup first. Settings.xml and other Paratext-owned files are written only when the project is new, so a
    later registration (or other settings made in Paratext) is never overwritten."""
    dst = d['paratext']
    state = json.load(open(os.path.join(build_dir, 'build_state.json'), encoding='utf-8'))
    if paratext_running(): print('REFUSED: close Paratext first.'); return False
    if not state['passed']: print('REFUSED: the last build did not pass.'); return False
    for fn, sha in state['files'].items():
        if _sha(os.path.join(build_dir, fn)) != sha: print(f'REFUSED: {fn} changed since the build; rebuild.'); return False
    record_p = os.path.join(build_dir, '..', f'install_record_{d["project"]}.json')
    record = json.load(open(record_p, encoding='utf-8')) if os.path.exists(record_p) else {}
    data = state['data']
    if os.path.exists(dst):
        s = open(os.path.join(dst, 'Settings.xml'), encoding='utf-8-sig').read()
        if 'XmlDictionary' not in s or f'<Name>{d["project"]}</Name>' not in s:
            print(f'REFUSED: {dst} exists but is not the {d["project"]} dictionary.'); return False
        for fn in [data] + MANAGED:
            p = os.path.join(dst, fn)
            if os.path.exists(p) and record.get(fn) and record[fn] != _sha(p):
                print(f'REFUSED: {fn} in {dst} was changed after the last install.'); return False
        bak = os.path.join(ROOT, 'backups', d['project'], datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
        os.makedirs(bak)
        for fn in [data] + MANAGED + FIRST_ONLY:
            if os.path.exists(os.path.join(dst, fn)): shutil.copy2(os.path.join(dst, fn), bak)
        print('backup:', bak)
    else:
        os.makedirs(dst)
    for fn in [data] + MANAGED:
        shutil.copyfile(os.path.join(build_dir, fn), os.path.join(dst, fn)); record[fn] = _sha(os.path.join(dst, fn))
    for fn in FIRST_ONLY:
        if not os.path.exists(os.path.join(dst, fn)): shutil.copyfile(os.path.join(build_dir, fn), os.path.join(dst, fn))
    json.dump(record, open(record_p, 'w', encoding='utf-8'), indent=1)
    print(f'installed {d["project"]} -> {dst}')
    return True

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

"""Build: read pinned sources -> render books -> validate -> write build/<lang>/<project>/ + reports/."""
import hashlib, json, os, re, tomllib
from .bible import split_verses, header
from .notes import read_tsv, Titles
from .render import render_book
from .validate import validate_book, known_markers
from . import typography

BOOKNUM = {b: i for i, b in enumerate(
    'GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN '
    'HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL MAT MRK LUK JHN ACT ROM 1CO 2CO GAL EPH PHP COL 1TH 2TH '
    '1TI 2TI TIT PHM HEB JAS 1PE 2PE 1JN 2JN 3JN JUD REV'.split(), start=1)}

def _read(p):
    with open(p, encoding='utf-8') as f: return f.read()

def paratext_file_num(book):
    n = BOOKNUM[book]
    return f'{n:02d}' if n < 40 else f'{n + 1:02d}'          # Paratext numbers NT books from 41

def source_file(folder, book):
    n = BOOKNUM[book]
    num = f'{n:02d}' if n < 40 else f'{n + 1:02d}'            # uW files: 57-TIT, 08-RUT (same scheme)
    p = os.path.join(folder, f'{num}-{book}.usfm')
    if not os.path.exists(p): raise FileNotFoundError(p)
    return p

def versification(vrs_path, book):
    for line in open(vrs_path, encoding='utf-8'):
        if line.startswith(book + ' '):
            return [int(x.split(':')[1]) for x in line.split()[1:]]
    raise KeyError(book)

class Context:
    """everything a build needs that does not depend on the book"""
    def __init__(self, cfg, root):
        self.cfg, self.root = cfg, root
        self.lock = json.load(open(os.path.join(root, 'sources', 'lock.json'), encoding='utf-8'))
        self.titles = Titles(self.S('ta'), self.S('tw'))
        pt_root = os.path.dirname(cfg['project']['paratext'])
        self.vrs = os.path.join(pt_root, 'eng.vrs')
        self.custom = open(os.path.join(root, 'paratext', 'custom.sty'), encoding='utf-8').read()
        self.known = known_markers(open(os.path.join(pt_root, 'usfm.sty'), encoding='utf-8-sig').read(), self.custom)
        self.rules = typography.load(root)
        with open(os.path.join(root, 'rules', 'ta_upstream.toml'), 'rb') as f:
            self.titles.set_upstream(tomllib.load(f))
        tn_up = os.path.join(root, 'rules', 'tn_upstream.toml')
        self.tn_upstream = tomllib.load(open(tn_up, 'rb')) if os.path.exists(tn_up) else {}
        reg_p = os.path.join(root, 'rules', 'article_chapters.tsv')
        if os.path.exists(reg_p) and 'ta' in cfg:                    # links into en_uta / en_utw
            from . import articles
            self.titles.set_registry(articles.load_registry(reg_p),
                                     {'ta': cfg['ta']['project'], 'tw': cfg['tw']['project']})

    def S(self, key):
        return os.path.join(self.root, 'sources', self.lock[key]['dir'])

    def book(self, book):
        """(notes, tsv problems, sources dict, versification chapter lengths)"""
        notes, problems = read_tsv(os.path.join(self.S('tn'), f'tn_{book}.tsv'), book)
        testament = 'OT' if BOOKNUM[book] < 40 else 'NT'
        ult_txt = _read(source_file(self.S('ult'), book))
        ust_txt = _read(source_file(self.S('ust'), book))
        org_txt = _read(source_file(self.S('uhb' if testament == 'OT' else 'ugnt'), book))
        (ult_v, ult_b), (ust_v, ust_b) = split_verses(ult_txt), split_verses(ust_txt)
        src = dict(testament=testament, ult_header=header(ult_txt), ult=ult_v, ust=ust_v,
                   ult_bridges=ult_b, ust_bridges=ust_b, orig=split_verses(org_txt)[0])
        return notes, problems, src, versification(self.vrs, book)

def build(cfg, root, lang, books):
    ctx = Context(cfg, root)
    lock, titles, custom, known = ctx.lock, ctx.titles, ctx.custom, ctx.known
    proj = cfg['project']['name']
    out_dir = os.path.join(root, 'build', lang, proj)
    rep_dir = os.path.join(root, 'reports', lang, lock['tn']['tag'])
    os.makedirs(out_dir, exist_ok=True); os.makedirs(rep_dir, exist_ok=True)
    all_ok, summary, all_fail, all_warn, all_typo = True, [], [], [], []
    for book in books:
        notes, problems, src, vch = ctx.book(book)
        usfm, info = render_book(book, notes, src, titles, cfg, vch, lock, ctx.rules)
        usfm2, _ = render_book(book, notes, src, titles, cfg, vch, lock, ctx.rules)   # Q10 determinism
        typo = info.pop('_typography', [])
        all_typo += [(book,) + d for d in typo]
        known_unres = frozenset(ctx.tn_upstream.get('unresolved_quotes', {}).get('ids', []))
        fail, warn = validate_book(book, usfm, notes, info, titles, known, vch, known_unresolved=known_unres)
        for u in sorted(titles.upstream_used):
            warn.append(f'UPSTREAM {book}: link to removed article {u} shown as plain text')
        titles.upstream_used.clear()
        fail = [f'TSV {p}' for p in problems] + fail
        if usfm != usfm2: fail.append(f'Q10 {book}: two builds from the same input differ')
        # Q5 extra: ULT verse coverage equals the project versification
        ult_v = src['ult']
        for c, nv in enumerate(vch, 1):
            have = sorted(v for (cc, v) in ult_v if cc == c and v > 0)   # verse 0 = Psalm title
            if have != list(range(1, nv + 1)): warn.append(f'Q5 {book} {c}: ULT verses {have[:3]}…{have[-3:]} vs eng.vrs 1..{nv}')
        fname = f'{paratext_file_num(book)}{book}{cfg["project"]["file_suffix"]}'
        open(os.path.join(out_dir, fname), 'wb').write(usfm.replace('\n', '\r\n').encode('utf-8'))
        resolved = sum(1 for i in info.values() if i.get('ok'))
        verse_notes = sum(1 for n in notes if isinstance(n.verse, int) or n.verse == 'front')
        summary.append(dict(book=book, file=fname, notes=len(notes), verse_notes=verse_notes,
                            intros=len(notes) - verse_notes, quotes_resolved=resolved, failures=len(fail),
                            warnings=len(warn), sha256=hashlib.sha256(usfm.encode('utf-8')).hexdigest()))
        all_fail += fail; all_warn += warn
        all_ok &= not fail
        print(f'{book}: {len(notes)} notes ({verse_notes} verse notes), quotes resolved {resolved}/{verse_notes}, '
              f'{len(fail)} failures, {len(warn)} warnings -> {fname}')
    open(os.path.join(out_dir, 'custom.sty'), 'wb').write(custom.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8'))
    report = dict(sources=lock, books=summary, failures=all_fail, warnings=all_warn, passed=all_ok)
    json.dump(report, open(os.path.join(rep_dir, 'build_report.json'), 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
    with open(os.path.join(rep_dir, 'build_report.md'), 'w', encoding='utf-8') as f:
        f.write(f'# utn build report: {", ".join(books)}\n\nResult: **{"PASSED" if all_ok else "FAILED"}**\n\n')
        f.write('| Book | Notes | Verse notes | Intros | Quotes resolved | Failures | Warnings |\n|---|---|---|---|---|---|---|\n')
        for s in summary:
            f.write(f'| {s["book"]} | {s["notes"]} | {s["verse_notes"]} | {s["intros"]} | {s["quotes_resolved"]} | {s["failures"]} | {s["warnings"]} |\n')
        f.write('\n## Sources\n\n' + '\n'.join(f'- {k}: {e["repo"]}@{e["tag"]} commit {e["commit"]}' for k, e in lock.items()))
        f.write('\n\n## Failures\n\n' + ('\n'.join('- ' + x for x in all_fail) or 'none'))
        f.write('\n\n## Warnings\n\n' + ('\n'.join('- ' + x for x in all_warn) or 'none') + '\n')
        f.write('\n## Apostrophe decisions to review (rules/apostrophes.toml, APOS-3: word-final ’)\n\n'
                'If one is wrong, add an [[exception]] to the rule file.\n\n| Book | Line | Context | Decided |\n|---|---|---|---|\n')
        for b, rid, ln, ctx_txt, res in all_typo:
            f.write(f'| {b} | {ln} | `{ctx_txt.replace("|", "¦")}` | {res} |\n')
    for x in all_fail[:40]: print('  FAIL', x)
    if len(all_fail) > 40: print(f'  … {len(all_fail) - 40} more failures in the report')
    print(f'Report: {os.path.join(rep_dir, "build_report.md")}')
    return all_ok

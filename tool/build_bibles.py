"""Build the ULT / UST as plain Paratext Bibles (alignment layer removed).

  python -I -X utf8 tool/build_bibles.py ult            # build + validate -> build/en/en_ult/, reports/en/<tag>/ult_report.md
  python -I -X utf8 tool/build_bibles.py ust
  python -I -X utf8 tool/build_bibles.py ult install    # copy a PASSED build into the project (Paratext closed)

Text changes: none except APOS-1 (word-medial ’ -> ʼ). Checks B1-B4 (utnbuild/plainbible.py), the en_utn line
checks (known markers, NFC, characters), versification coverage against eng.vrs, and determinism."""
import glob, hashlib, json, os, re, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild import plainbible, typography
from utnbuild.pipeline import BOOKNUM, paratext_file_num, versification
from utnbuild.validate import check_lines, known_markers
from utnbuild.install import install_files

def file_num(book):
    return 'A0' if book == 'FRT' else paratext_file_num(book)

def main(argv):
    if not argv or argv[0] not in ('ult', 'ust'):
        print(__doc__); return 2
    key = argv[0]
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    bcfg = cfg['bibles'][key]
    out_dir = os.path.join(ROOT, 'build', 'en', bcfg['project'])
    if argv[1:2] == ['install']:
        state = json.load(open(os.path.join(out_dir, 'build_state.json'), encoding='utf-8'))
        return 0 if install_files(ROOT, bcfg['paratext'], out_dir, state) else 1

    lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
    e = lock[key]
    src_dir = os.path.join(ROOT, 'sources', e['dir'])
    pt_root = os.path.dirname(bcfg['paratext'])
    known = known_markers(open(os.path.join(pt_root, 'usfm.sty'), encoding='utf-8-sig').read())
    rules = typography.load(ROOT)
    apos1 = [r for r in rules.rules if r['id'] == 'APOS-1']
    assert len(apos1) == 1 and apos1[0]['type'] == 'regex'
    vrs = os.path.join(pt_root, 'eng.vrs')

    fail, warn, files, apos_count = [], [], {}, 0
    paths = sorted(glob.glob(os.path.join(src_dir, '*.usfm')))
    os.makedirs(out_dir, exist_ok=True)
    for p in paths:
        book = os.path.basename(p)[3:6]
        src = open(p, encoding='utf-8').read()
        id_line = f'\\id {book} {bcfg["title"]} ({e["repo"]} {e["tag"]}, commit {e["commit"][:10]}), alignment removed, for Paratext'
        def make():
            t = plainbible.strip(src, id_line)
            return re.subn(apos1[0]['pattern'], apos1[0]['replace'], t)
        (out, n), (out2, _) = make(), make()
        apos_count += n
        if out != out2: fail.append(f'Q10 {book}: two builds differ')
        fail += plainbible.check(src, out, book)
        fail += check_lines(book, out, known, leftovers=['\\w ', '\\zaln', '\\ts\\*', 'x-occurrence'])
        sp = plainbible.space_before_punct(out)
        if sp: warn.append(f'SPACE {book}: {len(sp)} space(s) before punctuation, e.g. {sp[:3]}')
        if book in BOOKNUM:                                           # versification coverage (warning, like en_utn Q5)
            vch = versification(vrs, book)
            have = {}
            for c, v in plainbible._verses(out):                     # bridges (UST 2-3) cover each verse
                a, _, b = v.partition('-')
                have.setdefault(c, []).extend(str(x) for x in range(int(a), int(b or a) + 1))
            if len(have) != len(vch): warn.append(f'VRS {book}: {len(have)} chapters vs eng.vrs {len(vch)}')
            for c, nv in enumerate(vch, 1):
                vs = have.get(c, [])
                if vs != [str(x) for x in range(1, nv + 1)]:
                    warn.append(f'VRS {book} {c}: {len(vs)} verse numbers (first {vs[:2]}, last {vs[-2:]}) vs eng.vrs 1..{nv}')
        fn = f'{file_num(book)}{book}{bcfg["file_suffix"]}'
        with open(os.path.join(out_dir, fn), 'wb') as f: f.write(out.replace('\n', '\r\n').encode('utf-8'))
        files[fn] = dict(book=book, sha=hashlib.sha256(out.encode('utf-8')).hexdigest())
    passed = not fail
    json.dump(dict(passed=passed, files=files), open(os.path.join(out_dir, 'build_state.json'), 'w', encoding='utf-8'), indent=1)

    rep_dir = os.path.join(ROOT, 'reports', 'en', e['tag']); os.makedirs(rep_dir, exist_ok=True)
    rep_p = os.path.join(rep_dir, f'{key}_report.md')
    with open(rep_p, 'w', encoding='utf-8') as f:
        f.write(f'# {bcfg["project"]} build ({e["repo"]} {e["tag"]}, commit {e["commit"]})\n\n'
                f'Result: **{"PASSED" if passed else "FAILED"}**\n\n- books: {len(files)} ({" ".join(v["book"] for v in files.values())})\n'
                f'- APOS-1 word-medial apostrophes changed: {apos_count}\n')
        f.write('\n## Failures\n\n' + ('\n'.join('- ' + x for x in fail) or 'none'))
        f.write('\n\n## Warnings\n\n' + ('\n'.join('- ' + x for x in warn) or 'none') + '\n')
    print(f'{bcfg["project"]}: {len(files)} books, {len(fail)} failures, {len(warn)} warnings, APOS-1 {apos_count} -> {out_dir}')
    for x in fail[:30]: print('  FAIL', x)
    print('Report:', rep_p)
    return 0 if passed else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

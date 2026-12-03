"""Build unfoldingWord Translation Questions (en_tq TSV) as the Paratext project en_utq.

  python -I -X utf8 tool/build_tq.py            # build + validate -> build/en/en_utq/, reports/en/<tag>/tq_report.md
  python -I -X utf8 tool/build_tq.py TIT RUT    # a few books only (dry run: nothing is marked installable)
  python -I -X utf8 tool/build_tq.py install    # copy a PASSED full build into the project (Paratext closed)

Layout per verse (every verse of eng.vrs is present, so the project scrolls with the others):
  \\m
  \\v 2 \\zq Question?\\zq* \\zid ymzh\\zid*          (\\zrg 1:1-3\\zrg* first when the question covers several verses)
  \\pi1 Response.
A question on several verses sits at the first one. Text changes: the apostrophe rules only (rules/apostrophes.toml).

Checks
  T1  every TSV row appears exactly once (by ID); IDs unique within the book; 7 columns per row
  T2  question and response wording unchanged (apostrophe ʼ counted as ’)
  T3  each question at the first verse of its Reference, with the Reference shown when it spans verses
  T4  every Reference exists in the versification
  T5  chapters and verses complete and in order (eng.vrs)
  T6  questions keep their TSV order within a verse
  + en_utn line checks (known markers, balance, NFC, characters, no word-medial ’) and determinism"""
import csv, glob, hashlib, json, os, re, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild import typography
from utnbuild.bible import header
from utnbuild.pipeline import BOOKNUM, paratext_file_num, versification, source_file
from utnbuild.validate import check_lines, known_markers
from utnbuild.install import install_files

B = '\\'
REF = re.compile(r'^(\d+):(\d+(?:-\d+)?(?:,\d+(?:-\d+)?)*)$')
COLS = ['Reference', 'ID', 'Tags', 'Quote', 'Occurrence', 'Question', 'Response']

def verses_of(spec):
    out = []
    for part in spec.split(','):
        a, _, b = part.partition('-')
        out += list(range(int(a), int(b or a) + 1))
    return out

def read_tq(path, book, vch):
    rows, fail = [], []
    with open(path, encoding='utf-8', newline='') as f:
        data = list(csv.reader(f, delimiter='\t', quoting=csv.QUOTE_NONE))
    if data[0] != COLS: fail.append(f'T1 {book}: unexpected header {data[0]}')
    seen = set()
    for n, r in enumerate(data[1:], 2):
        if not any(x.strip() for x in r): continue
        if len(r) != 7: fail.append(f'T1 {book} row {n}: {len(r)} columns'); continue
        ref, qid, q, a = r[0].strip(), r[1].strip(), r[5].strip(), r[6].strip()
        if qid in seen: fail.append(f'T1 {book}: ID {qid} used twice')
        seen.add(qid)
        m = REF.match(ref)
        if not m: fail.append(f'T4 {book} {qid}: unreadable Reference {ref!r}'); continue
        c, vs = int(m.group(1)), verses_of(m.group(2))
        if not (1 <= c <= len(vch)) or any(not 1 <= v <= vch[c - 1] for v in vs):
            fail.append(f'T4 {book} {qid}: Reference {ref} is outside the versification'); continue
        if not q or not a: fail.append(f'T1 {book} {qid}: empty question or response')
        if r[3].strip() or r[2].strip(): fail.append(f'T1 {book} {qid}: Quote/Tags not empty (not supported yet)')
        rows.append(dict(ref=ref, id=qid, ch=c, v=min(vs), multi=len(vs) > 1, q=q, a=a))
    return rows, fail

def render(book, rows, vch, hdr, title, src_tag):
    by = {}
    for r in rows: by.setdefault((r['ch'], r['v']), []).append(r)
    out = [f'{B}id {book} {title} (en_tq {src_tag}) for Paratext', f'{B}usfm 3.0', f'{B}ide UTF-8',
           f'{B}h {hdr.get("h", book)}', f'{B}toc1 {hdr.get("toc1", book)}', f'{B}toc2 {hdr.get("toc2", book)}',
           f'{B}toc3 {hdr.get("toc3", book)}', f'{B}mt2 {title}', f'{B}mt1 {hdr.get("h", book)}']
    for c, nv in enumerate(vch, 1):
        out.append(f'{B}c {c}')
        open_empty = False
        for v in range(1, nv + 1):
            qs = by.get((c, v), [])
            if not qs:
                if not open_empty: out.append(f'{B}m'); open_empty = True
                out.append(f'{B}v {v}')
                continue
            open_empty = False
            for i, r in enumerate(qs):
                rng = f'{B}zrg {r["ref"]}{B}zrg* ' if r['multi'] else ''
                line = f'{rng}{B}zq {r["q"]}{B}zq* {B}zid {r["id"]}{B}zid*'
                out += [f'{B}m', f'{B}v {v} {line}'] if i == 0 else [f'{B}m {line}']
                out.append(f'{B}pi1 {r["a"]}')
    return '\n'.join(out) + '\n'

def validate(book, usfm, rows, vch):
    """re-parse the USFM (independent of render) and compare with the TSV rows"""
    fail = []
    found, order = {}, []
    ch, v, last = None, None, None
    verses = {}
    for line in usfm.split('\n'):
        mc = re.match(r'\\c (\d+)$', line)
        if mc: ch, v = int(mc.group(1)), None; verses[ch] = []; continue
        mv = re.match(r'\\v (\d+)( |$)', line)
        if mv: v = int(mv.group(1)); verses[ch].append(v)
        mz = re.search(r'\\zid (\S+)\\zid\*', line)
        if mz:
            qid = mz.group(1)
            if qid in found: fail.append(f'T1 {book}: {qid} appears more than once')
            q = re.search(r'\\zq (.*?)\\zq\*', line); rg = re.search(r'\\zrg (.*?)\\zrg\*', line)
            found[qid] = dict(ch=ch, v=v, q=q.group(1) if q else None, rg=rg.group(1) if rg else None, a=None)
            order.append(qid); last = qid; continue
        if line.startswith(B + 'pi1 ') and last:
            found[last]['a'] = line[5:]; last = None
    unapos = lambda s: re.sub(r'\s+', ' ', (s or '').replace('ʼ', '’')).strip()
    tsv_ids = [r['id'] for r in rows]
    for r in rows:
        f = found.get(r['id'])
        if not f: fail.append(f'T1 {book}: {r["id"]} ({r["ref"]}) missing'); continue
        if unapos(f['q']) != unapos(r['q']): fail.append(f'T2 {book} {r["id"]}: question differs: {f["q"]!r}')
        if unapos(f['a']) != unapos(r['a']): fail.append(f'T2 {book} {r["id"]}: response differs: {f["a"]!r}')
        if (f['ch'], f['v']) != (r['ch'], r['v']): fail.append(f'T3 {book} {r["id"]}: at {f["ch"]}:{f["v"]}, Reference {r["ref"]}')
        if (f['rg'] is not None) != r['multi'] or (f['rg'] and f['rg'] != r['ref']):
            fail.append(f'T3 {book} {r["id"]}: range label {f["rg"]!r} for Reference {r["ref"]}')
    for extra in set(found) - set(tsv_ids): fail.append(f'T1 {book}: {extra} is not in the TSV')
    if list(verses) != list(range(1, len(vch) + 1)): fail.append(f'T5 {book}: chapters {list(verses)[:3]}… vs eng.vrs 1..{len(vch)}')
    for c, nv in enumerate(vch, 1):
        if verses.get(c) != list(range(1, nv + 1)): fail.append(f'T5 {book} {c}: verses not 1..{nv} in order')
    pos = {q: i for i, q in enumerate(order)}
    by = {}
    for r in rows: by.setdefault((r['ch'], r['v']), []).append(r['id'])
    for key, ids in by.items():
        got = sorted((i for i in ids if i in pos), key=pos.get)
        if got != [i for i in ids if i in pos]: fail.append(f'T6 {book} {key[0]}:{key[1]}: order differs from the TSV')
    return fail

def main(argv):
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    tcfg = cfg['tq']
    out_dir = os.path.join(ROOT, 'build', 'en', tcfg['project'])
    if argv[:1] == ['install']:
        state = json.load(open(os.path.join(out_dir, 'build_state.json'), encoding='utf-8'))
        return 0 if install_files(ROOT, tcfg['paratext'], out_dir, state) else 1
    lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
    e = lock['tq']
    tq_dir = os.path.join(ROOT, 'sources', e['dir'])
    ult_dir = os.path.join(ROOT, 'sources', lock['ult']['dir'])
    pt_root = os.path.dirname(tcfg['paratext'])
    sty = open(os.path.join(ROOT, 'paratext', 'custom.sty'), encoding='utf-8').read()
    known = known_markers(open(os.path.join(pt_root, 'usfm.sty'), encoding='utf-8-sig').read(), sty)
    rules = typography.load(ROOT)
    all_books = sorted((os.path.basename(p)[3:6] for p in glob.glob(os.path.join(tq_dir, 'tq_*.tsv'))), key=BOOKNUM.get)
    books = [b.upper() for b in argv] or all_books
    subset = books != all_books

    os.makedirs(out_dir, exist_ok=True)
    fail, files, decisions, summary = [], {}, [], []
    for book in books:
        vch = versification(os.path.join(pt_root, 'eng.vrs'), book)
        rows, f1 = read_tq(os.path.join(tq_dir, f'tq_{book}.tsv'), book, vch)
        hdr = header(open(source_file(ult_dir, book), encoding='utf-8').read())
        def make():
            return rules.apply(render(book, rows, vch, hdr, tcfg['title'], e['tag']))
        (usfm, dec), (usfm2, _) = make(), make()
        decisions += [(book,) + d for d in dec]
        bf = f1 + validate(book, usfm, rows, vch) + check_lines(book, usfm, known)
        if usfm != usfm2: bf.append(f'Q10 {book}: two builds differ')
        fail += bf
        fn = f'{paratext_file_num(book)}{book}{tcfg["file_suffix"]}'
        with open(os.path.join(out_dir, fn), 'wb') as f: f.write(usfm.replace('\n', '\r\n').encode('utf-8'))
        files[fn] = dict(book=book, sha=hashlib.sha256(usfm.encode('utf-8')).hexdigest())
        summary.append((book, len(rows), sum(r['multi'] for r in rows), len(bf)))
    with open(os.path.join(out_dir, 'custom.sty'), 'wb') as f: f.write(sty.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8'))
    passed = not fail and not subset
    json.dump(dict(passed=passed, files=files), open(os.path.join(out_dir, 'build_state.json'), 'w', encoding='utf-8'), indent=1)

    rep_dir = os.path.join(ROOT, 'reports', 'en', e['tag']); os.makedirs(rep_dir, exist_ok=True)
    rep_p = os.path.join(rep_dir, 'tq_report.md')
    with open(rep_p, 'w', encoding='utf-8') as f:
        f.write(f'# {tcfg["project"]} build ({e["repo"]} {e["tag"]}, commit {e["commit"]})\n\n'
                f'Result: **{"PASSED" if not fail else "FAILED"}**{" (subset: not installable)" if subset else ""}\n\n'
                '| Book | Questions | Multi-verse | Failures |\n|---|---|---|---|\n')
        for b, n, m, nf in summary: f.write(f'| {b} | {n} | {m} | {nf} |\n')
        f.write(f'\nTotal: {sum(s[1] for s in summary)} questions\n')
        f.write('\n## Failures\n\n' + ('\n'.join('- ' + x for x in fail) or 'none'))
        f.write('\n\n## Apostrophe decisions to review (APOS-3)\n\n| Book | Line | Context | Decided |\n|---|---|---|---|\n')
        for b, rid, ln, ctx, res in decisions: f.write(f'| {b} | {ln} | `{ctx.replace("|", "¦")}` | {res} |\n')
    print(f'{tcfg["project"]}: {len(books)} books, {sum(s[1] for s in summary)} questions, {len(fail)} failures, '
          f'{len(decisions)} APOS-3 decisions -> {out_dir}' + (' (subset: not installable)' if subset else ''))
    for x in fail[:30]: print('  FAIL', x)
    print('Report:', rep_p)
    return 0 if not fail else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

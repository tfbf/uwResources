"""Q8 differential test: compare utnbuild's GL phrase for every verse note with the GLQuote produced by
unfoldingWord's tsv-quote-converters (crosscheck/run.mjs) from the same pinned sources.

  python -I -X utf8 tool/crosscheck.py TIT RUT [ROM ...]

Comparison is on the English word sequence: '…' (utnbuild) and '&' (uW) both mean a gap; punctuation ignored."""
import csv, io, json, os, re, subprocess, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context, source_file, BOOKNUM
from utnbuild.quotes import resolve

def words(s):
    """strict: same words, same braces, same inner punctuation; only the gap symbol (… vs &) and
    surrounding whitespace may differ"""
    s = s.replace('…', '&')
    s = re.sub(r'\s*&\s*', ' & ', s)
    return re.sub(r'\s+', ' ', s).strip()

def main(books):
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    ctx = Context(cfg, ROOT)
    out_dir = os.path.join(ROOT, 'reports', 'en', ctx.lock['tn']['tag'], 'crosscheck')
    os.makedirs(out_dir, exist_ok=True)
    total = 0; rows_out = []; counts = {}
    for b in books:
        ot = BOOKNUM[b] < 40
        js_out = os.path.join(out_dir, f'uw_glquotes_{b}.tsv')
        r = subprocess.run(['node', os.path.join(ROOT, 'crosscheck', 'run.mjs'), b,
                            os.path.join(ctx.S('tn'), f'tn_{b}.tsv'), source_file(ctx.S('ult'), b),
                            source_file(ctx.S('uhb' if ot else 'ugnt'), b), js_out],
                           cwd=os.path.join(ROOT, 'crosscheck'), capture_output=True, text=True, encoding='utf-8')
        print(r.stdout.strip() or r.stderr.strip()[:500])
        if r.returncode: sys.exit('tsv-quote-converters failed')
        with open(js_out, encoding='utf-8') as f:
            uw = {row['ID']: row for row in csv.DictReader(f, delimiter='\t', quoting=csv.QUOTE_NONE)}
        notes, _, src, _ = ctx.book(b)
        for n in notes:
            if not isinstance(n.verse, int): continue
            mine = resolve(n.quote, n.occ, n.verses, src['orig'], src['ult'], src['ust'], n.chapter,
                           src['ult_bridges'], src['ust_bridges'])
            theirs = uw.get(n.id, {}).get('GLQuote', '')
            total += 1
            if mine.general and not theirs:          # passage note without a quote: nothing to compare
                counts['no-quote'] = counts.get('no-quote', 0) + 1; continue
            a, t = words(mine.gl_phrase) if mine.ok else 'UNRESOLVED', words(theirs)
            if a == t:
                kind = 'exact'
            elif mine.ok and a.replace('{', '').replace('}', '') == t.replace('{', '').replace('}', '') \
                    and a.count('{') == a.count('}'):
                # documented: utnbuild keeps ULT braces on supplied words at a phrase edge or next to a gap
                kind = 'edge-braces'
            else:
                kind = 'different'
            counts[kind] = counts.get(kind, 0) + 1
            if kind != 'exact':
                rows_out.append(dict(kind=kind, book=b, ref=n.ref, id=n.id, quote=n.quote, occ=n.occ,
                                     utnbuild=mine.gl_phrase if mine.ok else 'UNRESOLVED', uw=theirs))
    agree = counts.get('exact', 0) + counts.get('edge-braces', 0) + counts.get('no-quote', 0)
    rate = agree / total if total else 0
    print(f'Agreement: {agree}/{total} = {rate:.2%}   {counts}')
    rows_out.sort(key=lambda d: d['kind'] != 'different')
    json.dump(rows_out, open(os.path.join(out_dir, 'disagreements.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    for d in rows_out[:25]:
        print(f'  [{d["kind"]}] {d["book"]} {d["ref"]} {d["id"]}: utnbuild={d["utnbuild"]!r}  uW={d["uw"]!r}')
    if counts.get('different'):
        sys.exit(f'Q8 FAIL: {counts["different"]} GL phrases differ from tsv-quote-converters')
    return rate

if __name__ == '__main__':
    main(sys.argv[1:] or ['TIT', 'RUT'])

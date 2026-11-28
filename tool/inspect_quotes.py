"""Print how particular notes resolve (for hand-checking and for building golden tests).
usage: inspect_quotes.py BOOK [ID ...] | BOOK --amp N | BOOK --occ2 N | BOOK --range"""
import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses, plain_verse
from utnbuild.notes import read_tsv
from utnbuild.quotes import resolve
from utnbuild.pipeline import source_file, BOOKNUM

lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])
book = sys.argv[1]
notes, _ = read_tsv(os.path.join(S('tn'), f'tn_{book}.tsv'), book)
ot = BOOKNUM[book] < 40
ult, ult_b = split_verses(open(source_file(S('ult'), book), encoding='utf-8').read())
ust, ust_b = split_verses(open(source_file(S('ust'), book), encoding='utf-8').read())
org = split_verses(open(source_file(S('uhb' if ot else 'ugnt'), book), encoding='utf-8').read())[0]
args = sys.argv[2:]
if args and args[0] == '--amp': sel = [n for n in notes if '&' in n.quote][:int(args[1])]
elif args and args[0] == '--occ2': sel = [n for n in notes if n.occ not in ('0', '1', '')][:int(args[1])]
elif args and args[0] == '--range': sel = [n for n in notes if n.verse_end and n.verse_end != n.verse]
elif args and args[0] == '--front': sel = [n for n in notes if n.verse == 'front'][:3]
else: sel = [n for n in notes if n.id in args]
for n in sel:
    print(f'== {n.ref} {n.id} occ={n.occ} quote: {n.quote}')
    if not isinstance(n.verse, int): print('   (not a verse note)'); continue
    for v in n.verses: print(f'   ULT {n.chapter}:{v}: {plain_verse(ult[(n.chapter, v)])}')
    r = resolve(n.quote, n.occ, n.verses, org, ult, ust, n.chapter, ult_b, ust_b)
    print(f'   ok={r.ok} GL: {r.gl_phrase!r} issues={r.issues}')
    for c in r.cells: print(f'     {c.orig:30} | ULT {r.ult.text(c.ult):35} | UST {r.ust.text(c.ust)}')

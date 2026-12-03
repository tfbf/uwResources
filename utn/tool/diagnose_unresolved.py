"""Classify unresolved tN quotes from the last build report: Ketiv/Qere-like (consonants differ or only points differ),
missing words, or alignment gaps. Prints the quote next to the original text."""
import json, os, re, sys, unicodedata
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses, norm
from utnbuild.pipeline import source_file, BOOKNUM
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])
rep = json.load(open(os.path.join(ROOT, 'reports', 'en', lock['tn']['tag'], 'build_report.json'), encoding='utf-8'))
cons = lambda w: ''.join(c for c in unicodedata.normalize('NFD', norm(w)) if not unicodedata.combining(c))
for f in rep['failures']:
    m = re.match(r'Q8 (\S+) (\S+) (\S+): (.*)', f)
    if not m: continue
    b, nid, ref, why = m.groups()
    row = next(l.split('\t') for l in open(os.path.join(S('tn'), f'tn_{b}.tsv'), encoding='utf-8') if f'\t{nid}\t' in l)
    ch = int(ref.split(':')[0]); vpart = ref.split(':')[1]
    verses = [0] if vpart == 'front' else list(range(int(vpart.split('-')[0]), int(vpart.split('-')[-1]) + 1))
    org = split_verses(open(source_file(S('uhb' if BOOKNUM[b] < 40 else 'ugnt'), b), encoding='utf-8').read())[0]
    words = [w for v in verses for w in re.findall(r'\\w ([^|\\]+)\|', org.get((ch, v), ''))]
    qwords = [w for p in row[4].split('&') for w in re.split(r'[\s־]+', p) if norm(w)]
    missing = [q for q in qwords if norm(q) not in {norm(w) for w in words}]
    cons_missing = [q for q in missing if cons(q) not in {cons(w) for w in words}]
    kind = ('alignment gap (words found, ULT not aligned)' if not missing else
            'points/accents differ only' if not cons_missing else
            'consonants differ (Ketiv/Qere or other text)')
    print(f'{b} {ref} {nid}: {kind}')
    print(f'    quote words not in text: {missing[:6]}')
    if cons_missing: print(f'    nearest text words: {[w for w in words if any(cons(w)[:2] == cons(q)[:2] for q in cons_missing)][:6]}')

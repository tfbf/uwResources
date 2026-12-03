"""Show source rows behind specific full-build failures (one-off diagnostics)."""
import json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses, plain_verse
from utnbuild.pipeline import source_file
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])
def rows(book):
    return [l.split('\t') for l in open(os.path.join(S('tn'), f'tn_{book}.tsv'), encoding='utf-8').read().split('\n')[1:] if l.count('\t') == 6]
print('== rc:// / [[ in NAM and PSA notes that are not ta/tw links')
for b in ('NAM', 'PSA'):
    for r in rows(b):
        for m in re.findall(r'\[\[rc://[^\]]*\]\]|\]\(rc://[^)]*\)', r[6]):
            if not re.search(r'/(ta/man|tw/dict)/', m): print(f'  {b} {r[0]} {r[1]}: {m}')
        for m in re.findall(r'rc://\S{0,60}', r[6]):
            if '[[' not in r[6] and '](' not in r[6]: print(f'  {b} {r[0]} {r[1]} bare: {m}')
print('== literal \\n inside alternate translations (ACT)')
for r in rows('ACT'):
    if r[6].count('Alternate translation:') == 1 and '\\n' in r[6].split('Alternate translation:')[1]:
        print(f'  ACT {r[0]} {r[1]}: …{r[6].split("Alternate translation:")[1][:160]}')
print('== unresolved quotes (sample)')
for b, nid in (('1SA', 'l2mw'), ('1SA', 'mdqe'), ('2KI', None), ('OBA', 'jd47')):
    org, _ = split_verses(open(source_file(S('uhb'), b), encoding='utf-8').read())
    for r in rows(b):
        if nid and r[1] != nid: continue
        if not nid: continue
        c, v = r[0].split(':')
        words = re.findall(r'\\w ([^|\\]+)\|', org.get((int(c), int(v)), ''))
        print(f'  {b} {r[0]} {r[1]} occ={r[5]} quote: {r[4]}')
        print(f'      UHB {c}:{v}: {" ".join(words)[:200]}')
print('== Psalm 3: ULT and UHB structure')
for k in ('ult', 'uhb'):
    t = open(source_file(S(k), 'PSA'), encoding='utf-8').read()
    i = t.index('\\c 3'); seg = t[i:t.index('\\v 2', i)]
    seg = re.sub(r'\\zaln-[se][^\\]*\\\*', '', seg); seg = re.sub(r'\\w ([^|]*)\|[^\\]*\\w\*', r'\1', seg)
    print(f'  {k}: {re.sub(r"\s+", " ", seg)[:260]}')
print('== tN PSA 3 rows')
for r in rows('PSA'):
    if r[0].startswith('3:front') or r[0] == '3:1': print(f'  {r[0]} {r[1]} occ={r[5]} quote={r[4][:40]}')

"""Which USFM markers inside ULT verses does plain_verse() not handle yet? (whole ULT)"""
import collections, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses, plain_verse
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
ult = os.path.join(ROOT, 'sources', lock['ult']['dir'])
bad, ex = collections.Counter(), {}
all_markers = collections.Counter()
for f in sorted(glob.glob(os.path.join(ult, '*.usfm'))):
    b = os.path.basename(f)[3:6]
    text = open(f, encoding='utf-8').read()
    vs, _ = split_verses(text)
    for (c, v), vt in vs.items():
        for m in re.findall(r'\\(\+?[a-z0-9-]+\*?)', vt): all_markers[m] += 1
        try:
            plain_verse(vt)
        except ValueError as e:
            left = re.findall(r'\\\+?[a-z0-9-]+\*?', str(e))
            for m in set(left):
                bad[m] += 1
                ex.setdefault(m, f'{b} {c}:{v}: ' + re.sub(r'\s+', ' ', vt)[:160])
print('markers inside ULT verses:', dict(all_markers.most_common()))
print('unhandled by plain_verse:', dict(bad.most_common()))
for m, e in ex.items(): print(f'  {m}: {e}')

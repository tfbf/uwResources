"""Build the tiny Figures of Speech TEST lists (Titus + Ruth) in two variants and check them.
  A -> build/en/termlists/test_A/ProjectBiblicalTerms.xml   (Category empty, Domain = topic)
  B -> build/en/termlists/test_B/ProjectBiblicalTerms.xml   (Category = topic, Domain = tA section)
usage: python -I -X utf8 tool/build_fos_test.py"""
import collections, os, re, sys, tomllib
import xml.etree.ElementTree as ET
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context, versification, BOOKNUM
from utnbuild import figures

cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
ctx = Context(cfg, ROOT)
rules = figures.load_rules(ROOT)
books = ['TIT', 'RUT']
terms, report, unkeyed = figures.collect(ctx, books, rules)

# ---- checks (QI1, QI4, QI5) ----
fails = []
total_refs_notes = sum(t['notes'] for t in terms.values())
if total_refs_notes != report['notes in scope']: fails.append(f'QI1: {total_refs_notes} notes in terms vs {report["notes in scope"]} in scope')
ids = list(terms)
if len(set(ids)) != len(ids) or any(not re.fullmatch(r'[a-z0-9_]+', i) for i in ids if '_note_' not in i and not re.fullmatch(r'[a-z0-9]+(_[GH]\d+)+', i)):
    fails.append('QI4: bad or duplicate Ids')
vrs = {b: versification(ctx.vrs, b) for b in books}
num2book = {BOOKNUM[b]: b for b in books}
for tid, t in terms.items():
    for r in t['refs']:
        bk, c, v = int(r[:3]), int(r[3:6]), int(r[6:])
        if bk not in num2book or c > len(vrs[num2book[bk]]) or v < 1 or v > vrs[num2book[bk]][c - 1]:
            fails.append(f'QI5: {tid} bad reference {r}')

out_root = os.path.join(ROOT, 'build', 'en', 'termlists')
for variant in 'AB':
    xml = figures.to_xml(terms, ctx, variant)
    ET.fromstring(xml.encode('utf-8'))                         # well-formed
    d = os.path.join(out_root, f'test_{variant}'); os.makedirs(d, exist_ok=True)
    with open(os.path.join(d, 'ProjectBiblicalTerms.xml'), 'w', encoding='utf-8', newline='\r\n') as f: f.write(xml)

by_topic = collections.Counter(t['topic'] for t in terms.values())
multi = {k: t for k, t in terms.items() if len(t['refs']) > 1}
print(dict(report))
print('terms per topic:', dict(by_topic.most_common()))
print(f'terms in 2+ verses (within TIT+RUT): {len(multi)}')
for k, t in sorted(multi.items(), key=lambda kv: -len(kv[1]['refs']))[:12]:
    print(f'   {k:32} {len(t["refs"]):2} verses  gloss: {t["glosses"].most_common(1)[0][0] if t["glosses"] else "?"}')
print('unkeyed:', unkeyed[:10])
print('FAILURES:', fails or 'none')
sys.exit(1 if fails else 0)

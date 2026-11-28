"""Print tA translate/toc.yaml section -> article slugs (to choose topics for the issue-terms list), with tN counts."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
ta = os.path.join(ROOT, 'sources', lock['ta']['dir'])
tn = os.path.join(ROOT, 'sources', lock['tn']['dir'])
cnt = collections.Counter()
for f in glob.glob(os.path.join(tn, 'tn_*.tsv')):
    for line in open(f, encoding='utf-8').read().split('\n')[1:]:
        c = line.split('\t')
        if len(c) == 7 and c[3] and c[0][0].isdigit() and 'intro' not in c[0]: cnt[c[3].split('/')[-1]] += 1
# toc.yaml: nested "- title:" / "link:" / "sections:" by indentation; track the path of titles
stack, rows = [], []
for line in open(os.path.join(ta, 'translate', 'toc.yaml'), encoding='utf-8'):
    m = re.match(r'(\s*)- title: "?(.*?)"?\s*$', line)
    if m:
        ind = len(m.group(1)); stack = [(i, t) for i, t in stack if i < ind] + [(ind, m.group(2))]; continue
    m = re.match(r'\s*link: (\S+)', line)
    if m: rows.append((' > '.join(t for _, t in stack[:-1]), m.group(1)))
groups = collections.defaultdict(list)
for sec, slug in rows: groups[sec].append(slug)
for sec, slugs in groups.items():
    used = [s for s in slugs if cnt[s]]
    if not used: continue
    print(f'{sec}  [{sum(cnt[s] for s in used)} notes]')
    print('    ' + ', '.join(f'{s}:{cnt[s]}' for s in used))

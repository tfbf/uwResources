"""Classify the tW links the build could not resolve: wrong category in the path, or article missing upstream."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
tw = os.path.join(ROOT, 'sources', lock['tw']['dir'], 'bible')
have = collections.defaultdict(list)
for p in glob.glob(os.path.join(tw, '*', '*.md')):
    cat = os.path.basename(os.path.dirname(p)); have[os.path.splitext(os.path.basename(p))[0]].append(cat)
rep = open(os.path.join(ROOT, 'reports', 'en', lock['tn']['tag'], 'tw_report.md'), encoding='utf-8').read()
miss = re.findall(r'link target (?:\.\./)+(\w+)/([\w-]+)\.md not found', rep)
kind, samples = collections.Counter(), collections.defaultdict(list)
for cat, slug in miss:
    k = 'exists in another category' if slug in have else 'does not exist anywhere'
    kind[k] += 1
    if len(samples[k]) < 15: samples[k].append(f'{cat}/{slug}' + (f' -> {have[slug]}' if slug in have else ''))
print(dict(kind))
for k, v in samples.items(): print(k, v)
print('distinct missing targets:', len(set(miss)), sorted(set(f'{c}/{s}' for c, s in miss))[:60])
other = [l for l in rep.split('\n') if l.startswith('- ') and 'link target' not in l and 'chapters' not in l]
print('other failures:', len(other)); [print('  ', o[:220]) for o in other[:10]]

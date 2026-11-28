"""Survey en_ta / en_tw (sizes, structure) and how en_tn / en_twl reference them."""
import collections, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])

ta = S('ta')
print('== tA manuals')
for man in sorted(d for d in os.listdir(ta) if os.path.isdir(os.path.join(ta, d)) and not d.startswith('.')):
    arts = [d for d in os.listdir(os.path.join(ta, man)) if os.path.isdir(os.path.join(ta, man, d))]
    words = sum(len(open(f, encoding='utf-8').read().split()) for a in arts for f in glob.glob(os.path.join(ta, man, a, '*.md')))
    print(f'  {man:12} {len(arts):4} articles  ~{words:,} words')
a = os.path.join(ta, 'translate', 'figs-abstractnouns')
print('  article files:', os.listdir(a))
body = open(os.path.join(a, '01.md'), encoding='utf-8').read()
print('  markdown in 01.md:', dict(collections.Counter(re.findall(r'^(#+|>|\* |\d+\. |\|)', body, re.M))),
      'links:', len(re.findall(r'\]\(', body)), 'rc:', len(re.findall(r'rc://', body)))
print('  toc/config:', [f for f in os.listdir(os.path.join(ta, 'translate')) if f.endswith('.yaml')])

tw = S('tw')
print('== tW')
for cat in sorted(os.listdir(os.path.join(tw, 'bible'))):
    fs = glob.glob(os.path.join(tw, 'bible', cat, '*.md'))
    words = sum(len(open(f, encoding='utf-8').read().split()) for f in fs)
    print(f'  {cat:8} {len(fs):4} articles  ~{words:,} words')
t = open(os.path.join(tw, 'bible', 'kt', 'faith.md'), encoding='utf-8').read()
print('  faith.md headings:', re.findall(r'^#+ .*', t, re.M)[:8])
print('  bible refs in faith.md:', len(re.findall(r'\]\(rc://[^)]*/tn/help/', t)) + len(re.findall(r'\(rc://\*/tn', t)))

tn = S('tn')
ta_refs, tw_refs, notes = collections.Counter(), collections.Counter(), 0
for f in glob.glob(os.path.join(tn, 'tn_*.tsv')):
    for line in open(f, encoding='utf-8').read().split('\n')[1:]:
        c = line.split('\t')
        if len(c) != 7: continue
        notes += 1
        if c[3]: ta_refs[c[3].split('/')[-1]] += 1
        for m in re.findall(r'rc://\*/ta/man/[^/]+/([^\]\)]+)', c[6]): ta_refs[m] += 1
        for m in re.findall(r'rc://\*/tw/dict/bible/([^\]\)]+)', c[6]): tw_refs[m] += 1
print(f'== en_tn: {notes} notes reference {len(ta_refs)} distinct tA articles ({sum(ta_refs.values())} refs) '
      f'and {len(tw_refs)} distinct tW articles ({sum(tw_refs.values())} refs)')
print('  top tA:', ta_refs.most_common(8))

"""Survey en_tn SupportReference usage: candidate 'translation issues' terms list (figures of speech etc.)."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
tn = os.path.join(ROOT, 'sources', lock['tn']['dir'])
ta = os.path.join(ROOT, 'sources', lock['ta']['dir'])
OT = set('GEN EXO LEV NUM DEU JOS JDG RUT 1SA 2SA 1KI 2KI 1CH 2CH EZR NEH EST JOB PSA PRO ECC SNG ISA JER LAM EZK DAN HOS JOL AMO OBA JON MIC NAM HAB ZEP HAG ZEC MAL'.split())
per = collections.Counter(); per_t = collections.defaultdict(collections.Counter)
no_sref = with_quote = 0; words_in_quote = collections.Counter(); amp = 0
for f in sorted(glob.glob(os.path.join(tn, 'tn_*.tsv'))):
    b = os.path.basename(f)[3:6]
    for line in open(f, encoding='utf-8').read().split('\n')[1:]:
        c = line.split('\t')
        if len(c) != 7 or 'intro' in c[0] or 'front' in c[0]: continue
        if not c[3]: no_sref += 1; continue
        slug = c[3].rstrip('/').split('/')[-1]
        per[slug] += 1; per_t[slug]['OT' if b in OT else 'NT'] += 1
        if c[4]: with_quote += 1; words_in_quote[min(len(c[4].split()), 6)] += 1
        if '&' in c[4]: amp += 1
fam = collections.Counter()
for s, n in per.items(): fam[s.split('-')[0]] += n
print('verse notes with a SupportReference:', sum(per.values()), '| without:', no_sref, '| distinct topics:', len(per))
print('by family:', dict(fam))
print('quote length (words, 6=6+):', dict(sorted(words_in_quote.items())), '| discontinuous (&):', amp)
for s, n in per.most_common(12):
    title = open(os.path.join(ta, 'translate', s, 'title.md'), encoding='utf-8').read().strip() if os.path.exists(os.path.join(ta, 'translate', s, 'title.md')) else '?'
    print(f'  {s:32} {title:38} {n:6}  OT {per_t[s]["OT"]:5} NT {per_t[s]["NT"]:5}')
print('smallest:', per.most_common()[-5:])

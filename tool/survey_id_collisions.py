"""How many lemma keys occur in more than one tA topic (and so need a -1/-2 suffix)? Whole Bible, list scope."""
import collections, glob, json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses
from utnbuild.notes import read_tsv
from utnbuild.pipeline import source_file, BOOKNUM
from utnbuild import figures

lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])
rules = figures.load_rules(ROOT); scope, func = set(rules['topics']), set(rules['function_words'])
topics_of = collections.defaultdict(set); verses_of = collections.defaultdict(set); lemmas_of = {}
same_lemma_diff_strong = collections.defaultdict(set)
for f in sorted(glob.glob(os.path.join(S('tn'), 'tn_*.tsv'))):
    b = os.path.basename(f)[3:6]
    notes, _ = read_tsv(f, b)
    orig = split_verses(open(source_file(S('uhb' if BOOKNUM[b] < 40 else 'ugnt'), b), encoding='utf-8').read())[0]
    for n in notes:
        if not isinstance(n.verse, int) or not n.sref or not n.quote: continue
        topic = n.sref.rstrip('/').split('/')[-1]
        if topic not in scope: continue
        k = figures.lemma_key(n.quote, n.occ, ''.join(orig.get((n.chapter, v), '') for v in n.verses), func)
        if not k: continue
        topics_of[k[0]].add(topic); verses_of[(k[0], topic)].add((b, n.chapter, n.verse)); lemmas_of[k[0]] = ' '.join(k[1])
        same_lemma_diff_strong[' '.join(k[1])].add(k[0])
all_terms = len(verses_of)
multi = {k: t for k, t in topics_of.items() if len(t) > 1}
need_suffix = sum(len(t) for t in multi.values())
major = {kt for kt, v in verses_of.items() if len(v) >= rules['major_min_verses']}
major_multi = collections.defaultdict(set)
for k, t in major: major_multi[k].add(t)
mm = {k: t for k, t in major_multi.items() if len(t) > 1}
print(f'All list: {all_terms} terms; lemma keys in 2+ topics: {len(multi)} -> {need_suffix} terms would carry -n')
print(f'Major list: {len(major)} terms; lemma keys in 2+ topics: {len(mm)} -> {sum(len(t) for t in mm.values())} terms would carry -n')
homographs = {l: s for l, s in same_lemma_diff_strong.items() if len(s) > 1}
print(f'same lemma spelling, different Strong\'s (homographs): {len(homographs)}')
for k, t in sorted(multi.items(), key=lambda kv: -len(kv[1]))[:8]:
    print(f'   {lemmas_of[k]:20} in {len(t)} topics: {", ".join(sorted(figures.topic_short(x) for x in t))}')

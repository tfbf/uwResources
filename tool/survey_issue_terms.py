"""How well do tN notes group into 'issue terms' (one entry per specific figure, with its own verse list)?

Grouping key = (tA topic, lemma key of the quoted original-language words), where the lemma key is the
sequence of Strong's numbers of the quote words with Hebrew prefix codes stripped (c:, b:, d:, …) and
function words removed (articles, 'and', object marker, …).
usage: survey_issue_terms.py [BOOK ...]   (default: all books)"""
import collections, glob, json, os, re, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.bible import split_verses, norm
from utnbuild.notes import read_tsv
from utnbuild.pipeline import source_file, BOOKNUM

lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', lock[k]['dir'])
# function words (Strong's): Greek article, καί, δέ, γάρ, ὅτι, αὐτός, ἐν, εἰς …; Hebrew אֵת, ו, ה, אֲשֶׁר, כִּי, לְ, בְּ, מִן …
FUNC = {'G35880', 'G25320', 'G11610', 'G10630', 'G37540', 'G08460', 'G17220', 'G15190', 'G37560', 'G15370',
        'H0853', 'H0834', 'H3588', 'H0413', 'H5921', 'H4480', 'H1931', 'H3605'}
WORD = re.compile(r'\\w ([^|\\]+)\|([^\\]*)\\w\*')

def strongs(attrs):
    m = re.search(r'strong="([^"]*)"', attrs)
    if not m: return []
    out = []
    for part in m.group(1).split(':'):              # UHB: "c:b:H1961" -> prefixes c, b + H1961
        part = part.strip()
        if re.fullmatch(r'[GH]\d+[a-z]?', part):
            core = re.sub(r'[a-z]$', '', part)
            if core.startswith('H'): core = 'H' + core[1:].zfill(4)
            out.append(core)
    return out

def quote_key(quote, occ, vtext):
    toks = [(w, a) for w, a in WORD.findall(vtext)]
    keys = [norm(w) for w, _ in toks]
    parts = [[norm(w) for w in re.split(r'[\s־]+', p) if norm(w)] for p in quote.split('&')]
    try: occ = max(1, int(occ))
    except ValueError: return None
    idx, pos = [], 0
    for n, seq in enumerate(parts):
        if not seq: return None
        hits = [i for i in range(pos if n else 0, len(keys) - len(seq) + 1) if keys[i:i + len(seq)] == seq]
        need = occ if n == 0 else 1
        if len(hits) < need: return None
        i = hits[need - 1]; idx += range(i, i + len(seq)); pos = i + len(seq)
    lem = [s for i in idx for s in strongs(toks[i][1]) if s not in FUNC]
    return tuple(lem) or None

books = sys.argv[1:] or sorted(os.path.basename(f)[3:6] for f in glob.glob(os.path.join(S('tn'), 'tn_*.tsv')))
groups = collections.defaultdict(set)        # (topic, key) -> {(book, ch, v)}
notes_per_group = collections.Counter(); unresolved = 0; total = 0
for b in books:
    notes, _ = read_tsv(os.path.join(S('tn'), f'tn_{b}.tsv'), b)
    orig = split_verses(open(source_file(S('uhb' if BOOKNUM[b] < 40 else 'ugnt'), b), encoding='utf-8').read())[0]
    for n in notes:
        if not isinstance(n.verse, int) or not n.sref or not n.quote: continue
        total += 1
        topic = n.sref.rstrip('/').split('/')[-1]
        key = None
        vt = ''.join(orig.get((n.chapter, v), '') for v in n.verses)
        key = quote_key(n.quote, n.occ, vt)
        if key is None: unresolved += 1; continue
        groups[(topic, key)].add((b, n.chapter, n.verse)); notes_per_group[(topic, key)] += 1

print(f'notes: {total}, no lemma key: {unresolved}, distinct terms: {len(groups)}')
by_topic = collections.defaultdict(list)
for (t, k), vs in groups.items(): by_topic[t].append(len(vs))
for t in ['figs-metaphor', 'figs-idiom', 'figs-metonymy', 'figs-abstractnouns', 'figs-activepassive', 'figs-explicit',
          'figs-rquestion', 'figs-personification', 'figs-synecdoche', 'figs-doublet']:
    s = by_topic.get(t, [])
    if not s: continue
    print(f'  {t:22} terms {len(s):6}  in 1 verse {sum(1 for x in s if x == 1):6}  in 2+ verses {sum(1 for x in s if x > 1):5}'
          f'  verses covered by 2+ terms {sum(x for x in s if x > 1):6}  largest {max(s)}')
SCOPE = {'figs-apostrophe', 'figs-aside', 'figs-doublet', 'figs-euphemism', 'figs-hendiadys', 'figs-hyperbole', 'figs-idiom',
         'figs-irony', 'figs-litany', 'figs-litotes', 'figs-merism', 'figs-metaphor', 'figs-metonymy', 'figs-parallelism',
         'figs-personification', 'figs-pastforfuture', 'figs-rquestion', 'figs-simile', 'figs-synecdoche', 'figs-exmetaphor',
         'figs-abstractnouns', 'figs-activepassive', 'figs-possession', 'figs-doublenegatives', 'figs-nominaladj',
         'figs-genericnoun', 'grammar-collectivenouns'}
sc = {k: v for k, v in groups.items() if k[0] in SCOPE}
major = {k: v for k, v in sc.items() if len(v) >= 2}
print(f'SCOPE: All list {len(sc)} terms / {sum(len(v) for v in sc.values())} refs;  '
      f'Major list (2+ verses) {len(major)} terms / {sum(len(v) for v in major.values())} refs')
for lim in (3, 5):
    m = {k: v for k, v in sc.items() if len(v) >= lim}
    print(f'   if Major = {lim}+ verses: {len(m)} terms / {sum(len(v) for v in m.values())} refs')
print('largest terms:')
for (t, k), vs in sorted(groups.items(), key=lambda kv: -len(kv[1]))[:15]:
    print(f'  {t:22} {" ".join(k)[:40]:40} {len(vs):4} verses')

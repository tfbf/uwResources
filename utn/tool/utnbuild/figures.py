"""Figures of Speech term lists in Paratext Biblical Terms XML (see rules/issue_terms.toml).

Conventions follow Paratext's own topic lists (Numbers.xml, InclusiveExclusiveWe.xml):
ASCII snake_case Ids, plain Gloss, 9-digit verse references BBBCCCVVV (canonical book number)."""
import collections, os, re, tomllib
from xml.sax.saxutils import escape
from .bible import norm, nfc, QUOTE_SPLIT
from .notes import split_note
from .quotes import resolve
from .translit import translit
from .pipeline import BOOKNUM

WORD = re.compile(r'\\w ([^|\\]+)\|([^\\]*)\\w\*')

def load_rules(root):
    with open(os.path.join(root, 'rules', 'issue_terms.toml'), 'rb') as f: return tomllib.load(f)

def _strongs_lemmas(attrs):
    s = re.search(r'strong="([^"]*)"', attrs); l = re.search(r'lemma="([^"]*)"', attrs)
    if not s: return []
    nums = []
    for part in s.group(1).split(':'):
        part = part.strip()
        if re.fullmatch(r'[GH]\d+[a-z]?', part):
            core = re.sub(r'[a-z]$', '', part)
            nums.append('H' + core[1:].zfill(4) if core.startswith('H') else core)
    lemma = nfc(l.group(1)) if l else ''
    return [(n, lemma) for n in nums]          # Hebrew prefixes have no Strong's number of their own here

def lemma_key(quote, occ, vtext, func):
    """(strong numbers tuple, lemma display list) of the quote words, function words removed; None if unresolvable"""
    toks = WORD.findall(vtext)
    keys = [norm(w) for w, _ in toks]
    parts = [[norm(w) for w in QUOTE_SPLIT.split(p) if norm(w)] for p in quote.split('&')]
    try: occ = max(1, int(occ))
    except ValueError: return None
    idx, pos = [], 0
    for n, seq in enumerate(parts):
        if not seq: return None
        hits = [i for i in range(pos if n else 0, len(keys) - len(seq) + 1) if keys[i:i + len(seq)] == seq]
        need = occ if n == 0 else 1
        if len(hits) < need: return None
        i = hits[need - 1]; idx += range(i, i + len(seq)); pos = i + len(seq)
    nums, lems = [], []
    for i in idx:
        for num, lem in _strongs_lemmas(toks[i][1]):
            if num in func: continue
            nums.append(num)
            if lem and lem not in lems: lems.append(lem)
    return (tuple(nums), lems) if nums else None

def paratext_strong(num):
    """UGNT writes Greek Strong's numbers in 5 digits (G00260 = G0026, last digit = variant); Paratext uses G0026"""
    if num.startswith('G') and len(num) == 6: return num[:5]
    return num

def topic_short(slug):
    return re.sub(r'^(figs|grammar)-', '', slug)

def plain(md, titles):
    s = md.replace('\\n', ' ')
    s = re.sub(r'\[\[(rc://[^\]]+)\]\]', lambda m: titles.rc(m.group(1)) or '', s)
    s = re.sub(r'\[([^\[\]]+)\]\([^)]*\)', r'\1', s)
    s = s.replace('**', '')
    s = re.sub(r'\[([^\[\]]+)\]', r'“\1”', s)
    return re.sub(r'\s+', ' ', s).strip()

def trim_gloss(gloss, topic, rules):
    """drop leading/trailing function words (rules/issue_terms.toml); never braces, never everything"""
    lead, trail = set(rules.get('gloss_trim_leading', [])), set(rules.get('gloss_trim_trailing', []))
    keep_the = topic in set(rules.get('gloss_keep_the', []))
    toks = gloss.split()
    word = lambda t: re.sub(r'[,.;:!?“”‘’"()]', '', t).lower()
    trimmable = lambda t, s: '{' not in t and '}' not in t and t != '…' and word(t) in s
    out = list(toks)
    while out and trimmable(out[0], lead) and not (keep_the and word(out[0]) == 'the'): out.pop(0)
    while out and trimmable(out[-1], trail): out.pop()
    while out and out[0] == '…': out.pop(0)
    while out and out[-1] == '…': out.pop()
    res = ' '.join(out).strip(' ,;:')
    return res or gloss

GRAMMAR = {'figs-abstractnouns', 'figs-activepassive', 'figs-possession', 'figs-doublenegatives', 'figs-nominaladj',
           'figs-genericnoun', 'grammar-collectivenouns'}

def section_of(topic):
    if topic == 'figs-exmetaphor': return 'Biblical Imagery'
    return 'Grammar' if topic in GRAMMAR else 'Figures of Speech'

# ---------------------------------------------------------------- collecting terms

def collect(ctx, books, rules):
    """terms keyed by (topic, strongs) where strongs = 'H6440 H3068' (or 'note:BOOK:ID' if the quote has no
    usable lemma). Each: dict(topic, nums, lemmas, lang, refs:set, glosses:Counter, notes)"""
    scope, func = set(rules['topics']), set(rules['function_words'])
    terms, report, unkeyed = {}, collections.Counter(), []
    for b in books:
        notes, _, src, _ = ctx.book(b)
        lang = 'hebrew' if BOOKNUM[b] < 40 else 'greek'
        for n in notes:
            if not isinstance(n.verse, int) or not n.sref: continue
            topic = n.sref.rstrip('/').split('/')[-1]
            if topic not in scope: continue
            report['notes in scope'] += 1
            vt = ''.join(src['orig'].get((n.chapter, v), '') for v in n.verses)
            k = lemma_key(n.quote, n.occ, vt, func) if n.quote else None
            if k: key, nums, lemmas = (topic, ' '.join(k[0])), k[0], k[1]
            else:
                key, nums, lemmas = (topic, f'note:{b}:{n.id}'), (), []
                unkeyed.append(f'{b} {n.ref} {n.id}')
            t = terms.setdefault(key, dict(topic=topic, nums=nums, lemmas=lemmas, lang=lang, refs=set(),
                                           glosses=collections.Counter(), notes=0))
            ref = f'{BOOKNUM[b]:03d}{n.chapter:03d}{n.verse:03d}'
            if ref in t['refs']: report['duplicate in same verse'] += 1
            t['refs'].add(ref); t['notes'] += 1
            r = resolve(n.quote, n.occ, n.verses, src['orig'], src['ult'], src['ust'], n.chapter,
                        src['ult_bridges'], src['ust_bridges'])
            if r.ok and not r.general: t['glosses'][trim_gloss(r.gl_phrase, topic, rules)] += 1
    report['terms'] = len(terms); report['notes without lemma key (own term)'] = len(unkeyed)
    return terms, report, unkeyed

# ---------------------------------------------------------------- the ID registry (rules/term_ids.tsv)
#
# A permanent table: (topic, strongs) -> Id. Paratext stores a team's renderings under the term Id, so an Id,
# once given, never changes and is never reused. Rules for NEW figures (first build, or new in a later release):
#   - base = the lemma(s) in Greek/Hebrew script ("בַּיִת", "מָצָא חֵן עַיִן")
#   - a base used by only one figure (now and in the registry) gets the bare base as Id: "ἀγάπη"
#   - otherwise figures get base-1, base-2, … (SIL Biblical Terms style), numbered in tA topic order then
#     Strong's numbers; a bare Id already in the registry counts as number 1, so new ones continue at -2
#   - figures that disappear from a release are marked 'retired' (Id kept, never reused); if they come back,
#     they get their old Id again

REG_COLS = ['id', 'topic', 'strongs', 'lemmas', 'assigned_in', 'status']

def load_registry(path):
    rows = {}
    if os.path.exists(path):
        with open(path, encoding='utf-8') as f:
            lines = f.read().split('\n')
        assert lines[0].split('\t') == REG_COLS, f'{path}: unexpected header'
        for ln in lines[1:]:
            if not ln.strip(): continue
            r = dict(zip(REG_COLS, ln.split('\t')))
            rows[(r['topic'], r['strongs'])] = r
    return rows

def save_registry(path, rows):
    with open(path, 'w', encoding='utf-8', newline='\n') as f:
        f.write('\t'.join(REG_COLS) + '\n')
        for r in sorted(rows.values(), key=lambda r: (r['id'])):
            f.write('\t'.join(r[c] for c in REG_COLS) + '\n')

def _base(key, t):
    if t['lemmas']: return ' '.join(t['lemmas'])
    _, b, nid = key[1].split(':')                    # no usable lemma: an ASCII id from the note itself
    return f'{topic_short(key[0])}-{b.lower()}-{nid}'

def assign_ids(terms, registry, tag, topic_order):
    """returns (ids: key->Id, new: [rows], retired: [rows], problems: [str]); updates `registry` in place"""
    problems, new_rows, retired = [], [], []
    before = {k: r['id'] for k, r in registry.items()}
    # bases and numbers already taken in the registry
    taken = collections.defaultdict(set)              # base -> {0 (bare), 1, 2, …}
    for (topic, strongs), r in registry.items():
        m = re.fullmatch(r'(.*)-(\d+)', r['id'])
        if m and m.group(1) == r['lemmas']: taken[r['lemmas']].add(int(m.group(2)))
        else: taken[r['id']].add(0)
    fresh = collections.defaultdict(list)             # base -> [keys]
    for key, t in terms.items():
        if key in registry:
            if registry[key]['status'] != 'active': registry[key]['status'] = 'active'
        else:
            fresh[_base(key, t)].append(key)
    order = {s: i for i, s in enumerate(topic_order)}
    for base in sorted(fresh):
        keys = sorted(fresh[base], key=lambda k: (order.get(k[0], 999), k[1]))
        used = taken[base]
        if not used and len(keys) == 1:
            ids = [base]
        else:
            start = max(used | ({1} if 0 in used else set()) | {0}) + 1
            ids = [f'{base}-{start + i}' for i in range(len(keys))]
        for key, tid in zip(keys, ids):
            row = dict(id=tid, topic=key[0], strongs=key[1], lemmas=base if terms[key]['lemmas'] else '',
                       assigned_in=tag, status='active')
            registry[key] = row; new_rows.append(row)
            used.add(0 if tid == base else int(tid.rsplit('-', 1)[1]))
    for key, r in registry.items():
        if key not in terms and r['status'] == 'active':
            r['status'] = 'retired'; retired.append(r)
    # guardrails: existing Ids unchanged, all Ids unique
    for k, old in before.items():
        if registry[k]['id'] != old: problems.append(f'REG: Id of {k} changed {old} -> {registry[k]["id"]}')
    seen = collections.Counter(r['id'] for r in registry.values())
    problems += [f'REG: Id used twice: {i}' for i, c in seen.items() if c > 1]
    return {k: registry[k]['id'] for k in terms}, new_rows, retired, problems

# ---------------------------------------------------------------- Paratext XML

def subtitle(ctx, topic):
    p = os.path.join(ctx.S('ta'), 'translate', topic, 'sub-title.md')
    if not os.path.exists(p): return ''
    with open(p, encoding='utf-8') as f: return f.read().strip()

def to_xml(terms, ids, ctx, min_verses=1):
    """Category = tA topic title, Domain = tA section (variant B, tested 2026-11-28)."""
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<BiblicalTermsList>']
    for key in sorted(terms, key=lambda k: ids[k]):
        t = terms[key]
        if len(t['refs']) < min_verses: continue
        title = ctx.titles.ta(t['topic']) or t['topic']
        gloss = t['glosses'].most_common(1)[0][0] if t['glosses'] else title
        definition = f'{title}: {subtitle(ctx, t["topic"])}'.rstrip(': ')
        tl = ' '.join(translit(l, 'hbo' if t['lang'] == 'hebrew' else 'grc') for l in t['lemmas']) or ids[key]
        out.append(f'  <Term Id="{escape(ids[key], {chr(34): "&quot;"})}">')
        if len(t['nums']) == 1: out.append(f'    <Strong>{paratext_strong(t["nums"][0])}</Strong>')
        out.append(f'    <Transliteration>{escape(tl)}</Transliteration>')
        out.append(f'    <Category>{escape(title)}</Category>')
        out.append(f'    <Domain>{section_of(t["topic"])}</Domain>')
        out.append(f'    <Language>{t["lang"]}</Language>')
        out.append(f'    <Definition>{escape(definition)}</Definition>')
        out.append(f'    <Gloss>{escape(gloss)}</Gloss>')
        out.append('    <References>')
        out += [f'      <Verse>{r}</Verse>' for r in sorted(t['refs'])]
        out.append('    </References>')
        out.append('  </Term>')
    out.append('</BiblicalTermsList>')
    return '\n'.join(out) + '\n'


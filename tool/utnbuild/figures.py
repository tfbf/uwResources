"""Figures of Speech term lists in Paratext Biblical Terms XML (see rules/issue_terms.toml).

Conventions follow Paratext's own topic lists (Numbers.xml, InclusiveExclusiveWe.xml):
ASCII snake_case Ids, plain Gloss, 9-digit verse references BBBCCCVVV (canonical book number)."""
import collections, os, re, tomllib
from xml.sax.saxutils import escape
from .bible import norm, nfc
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

def collect(ctx, books, rules):
    """terms: Id -> dict(topic, nums, lemmas, lang, refs:set, glosses:Counter, first_note, books)"""
    scope, func = set(rules['topics']), set(rules['function_words'])
    terms, report = {}, collections.Counter()
    unkeyed = []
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
            if k:
                tid = topic_short(topic) + '_' + '_'.join(k[0])
                lemmas = k[1]
            else:
                tid = f'{topic_short(topic)}_note_{b.lower()}_{n.id}'; lemmas = []; unkeyed.append((b, n.ref, n.id))
            t = terms.setdefault(tid, dict(topic=topic, nums=k[0] if k else (), lemmas=lemmas, lang=lang, refs=set(),
                                          glosses=collections.Counter(), first=None, notes=0))
            ref = f'{BOOKNUM[b]:03d}{n.chapter:03d}{n.verse:03d}'
            if ref in t['refs']: report['duplicate in same verse'] += 1
            t['refs'].add(ref); t['notes'] += 1
            r = resolve(n.quote, n.occ, n.verses, src['orig'], src['ult'], src['ust'], n.chapter,
                        src['ult_bridges'], src['ust_bridges'])
            if r.ok and not r.general: t['glosses'][r.gl_phrase] += 1
            if t['first'] is None: t['first'] = n
    report['terms'] = len(terms); report['notes without lemma key (own term)'] = len(unkeyed)
    return terms, report, unkeyed

def to_xml(terms, ctx, variant):
    """variant 'A': Category empty, Domain = topic title.  'B': Category = topic title, Domain = tA section."""
    out = ['<?xml version="1.0" encoding="utf-8"?>', '<BiblicalTermsList>']
    for tid in sorted(terms):
        t = terms[tid]
        title = ctx.titles.ta(t['topic']) or t['topic']
        gloss = t['glosses'].most_common(1)[0][0] if t['glosses'] else title
        paras, alt = split_note(t['first'].note)
        definition = plain(' '.join(paras), ctx.titles) + (' Alternate translation: ' + plain(alt, ctx.titles) if alt else '')
        definition += f' (tA: {title})'
        section = 'Figures of Speech' if t['topic'].startswith('figs-') and t['topic'] not in (
            'figs-abstractnouns', 'figs-activepassive', 'figs-possession', 'figs-doublenegatives', 'figs-nominaladj',
            'figs-genericnoun') else 'Grammar'
        if t['topic'] == 'figs-exmetaphor': section = 'Biblical Imagery'
        translit_txt = ' '.join(translit(l, 'hbo' if t['lang'] == 'hebrew' else 'grc') for l in t['lemmas']) or tid
        out.append(f'  <Term Id="{escape(tid)}">')
        if len(t['nums']) == 1: out.append(f'    <Strong>{paratext_strong(t["nums"][0])}</Strong>')
        out.append(f'    <Transliteration>{escape(translit_txt)}</Transliteration>')
        out.append(f'    <Category>{escape(title) if variant == "B" else ""}</Category>')
        out.append(f'    <Domain>{escape(title if variant == "A" else section)}</Domain>')
        out.append(f'    <Language>{t["lang"]}</Language>')
        out.append(f'    <Definition>{escape(definition)}</Definition>')
        out.append(f'    <Gloss>{escape(gloss)}</Gloss>')
        out.append('    <References>')
        out += [f'      <Verse>{r}</Verse>' for r in sorted(t['refs'])]
        out.append('    </References>')
        out.append('  </Term>')
    out.append('</BiblicalTermsList>')
    return '\n'.join(out) + '\n'

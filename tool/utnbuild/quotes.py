"""Resolve a tN Quote (Greek/Hebrew) + Occurrence to:
  - the original-language words, in original order, with the ULT and UST words aligned to each
  - the GL phrase: all ULT words aligned to the quote, in ULT order, '…' for gaps (guardrail Q8)

Quote syntax: words separated by spaces (and maqaf in Hebrew); '&' separates discontinuous parts.
Occurrence n: the n-th time the first part occurs in the verse(s); -1 = every occurrence (we show the first
and report it); parts after '&' are the next occurrence after the previous part."""
import re
from dataclasses import dataclass, field
from .bible import Aligned, norm, display_orig, QUOTE_SPLIT

@dataclass
class Cell:
    orig: str
    ult: list
    ust: list

@dataclass
class Resolved:
    ok: bool
    cells: list = field(default_factory=list)
    gl_phrase: str = ''
    issues: list = field(default_factory=list)
    ult: Aligned = None
    ust: Aligned = None
    general: bool = False       # passage note without a quote (Occurrence 0), e.g. ROM 3:1-9

def _quote_parts(quote):
    return [[norm(w) for w in QUOTE_SPLIT.split(p) if norm(w)] for p in quote.split('&')]

def _span(bridges, ch, v):
    for (c, s), e in bridges.items():
        if c == ch and s <= v <= e: return s, e
    return v, v

def _source_alignment(src_v, bridges, orig_v, ch, verses):
    """Aligned object for a target Bible plus a function giving the alignment key of the i-th original
    word of verse v. In a verse bridge (e.g. UST 3JN 1:6-7) the target text sits under the first verse and
    x-occurrence is counted across the whole bridged span of the original text."""
    al, keyfn_tables = Aligned(), {}
    for v in verses:
        s, e = _span(bridges, ch, v)
        if s in al.verse_start: continue
        al.add_verse(s, src_v.get((ch, s), ''))
        seen = {}
        for vv in range(s, e + 1):
            for i, w in enumerate(re.findall(r'\\w ([^|\\]+)\|', orig_v.get((ch, vv), ''))):
                k = norm(w); seen[k] = seen.get(k, 0) + 1
                keyfn_tables[(vv, i)] = (s, k, seen[k])
    return al, lambda v, i: keyfn_tables.get((v, i))

def resolve(quote, occurrence, verses, orig_v, ult_v, ust_v, ch, ult_bridges=None, ust_bridges=None):
    """verses: list of verse numbers (more than one for a range note)"""
    if not quote.strip() and occurrence.strip() in ('0', ''):
        return Resolved(True, general=True)
    words = []                                  # (verse, index in verse, display word, quote-matching key)
    for v in verses:
        if (ch, v) not in orig_v:
            return Resolved(False, issues=[f'verse {ch}:{v} missing in original text'])
        for i, w in enumerate(re.findall(r'\\w ([^|\\]+)\|', orig_v[(ch, v)])):
            words.append((v, i, w, norm(w)))
    ult, ult_key = _source_alignment(ult_v, ult_bridges or {}, orig_v, ch, verses)
    ust, ust_key = _source_alignment(ust_v, ust_bridges or {}, orig_v, ch, verses)
    keys = [w[3] for w in words]
    parts = _quote_parts(quote)
    if not parts or not parts[0]:
        return Resolved(False, issues=['empty quote'], ult=ult, ust=ust)
    try:
        occ = int(occurrence)
    except ValueError:
        return Resolved(False, issues=[f'bad occurrence {occurrence!r}'], ult=ult, ust=ust)
    issues = []
    if occ == -1:
        issues.append('occurrence -1 (all occurrences): showing the first'); occ = 1
    if occ < 1:
        return Resolved(False, issues=[f'occurrence {occ} for a verse note'], ult=ult, ust=ust)
    idx, pos = [], 0
    for n, seq in enumerate(parts):
        start = pos if n else 0
        hits = [i for i in range(start, len(keys) - len(seq) + 1) if keys[i:i + len(seq)] == seq]
        need = occ if n == 0 else 1
        if len(hits) < need:
            return Resolved(False, issues=issues + [f'quote part {n + 1} not found in text'], ult=ult, ust=ust)
        i = hits[need - 1]; idx += range(i, i + len(seq)); pos = i + len(seq)
    cells = []
    for i in idx:
        v, wi, w, _ = words[i]
        cells.append(Cell(display_orig(w), list(ult.amap.get(ult_key(v, wi), [])), list(ust.amap.get(ust_key(v, wi), []))))
    # merge neighbours that ULT aligned as one group (same English words)
    merged = []
    for c in cells:
        if merged and c.ult and merged[-1].ult == c.ult:
            merged[-1].orig += ' ' + c.orig
            merged[-1].ust = sorted(set(merged[-1].ust) | set(c.ust))
        else:
            merged.append(Cell(c.orig, c.ult, c.ust))
    allpos = [p for c in cells for p in c.ult]
    if not allpos:
        return Resolved(False, cells=merged, issues=issues + ['no ULT words aligned to the quote'], ult=ult, ust=ust)
    unaligned = [c.orig for c in merged if not c.ult]
    if unaligned:
        issues.append('original word(s) with no ULT alignment: ' + ' '.join(unaligned))
    if not any(c.ust for c in merged):
        issues.append('no UST words aligned to the quote')
    return Resolved(True, merged, ult.text(allpos), issues, ult, ust)

"""Prototype: build interlinear cells for tN quotes from UGNT/UHB + aligned ULT.
usage: interlin.py ULT.usfm ORIG.usfm tn_BOOK.tsv CH V1 V2
prints JSON: [{ref,id,quote,occ,cells:[[orig,eng],...],gl_phrase}]"""
import json, re, sys, unicodedata

def nfc(s): return unicodedata.normalize('NFC', s)
PUNCT = re.compile(r'[\s,.;:·;!?“”"()\[\]—–\-׃־׀]+')  # note: keep ’ (elision) inside words
def norm(w):
    w = nfc(w).replace('’', '’').replace("'", '’')
    return PUNCT.sub('', w)

def verses(text):
    out = {}; ch = None
    for m in re.finditer(r'\\c (\d+)|\\v (\d+)', text):
        pass
    parts = re.split(r'(\\c \d+|\\v \d+)', text)
    ch = vs = None
    for p in parts:
        mc = re.fullmatch(r'\\c (\d+)', p); mv = re.fullmatch(r'\\v (\d+)', p)
        if mc: ch = int(mc.group(1)); vs = None
        elif mv: vs = int(mv.group(1)); out[(ch, vs)] = ''
        elif ch and vs: out[(ch, vs)] += p
    return out

def orig_words(vtext):
    return [nfc(m.group(1)) for m in re.finditer(r'\\w ([^|\\]+)\|', vtext)]

def ult_alignment(vtext):
    """returns (eng_words list, map (orig_norm, occ) -> [eng positions])"""
    tok = re.finditer(r'\\zaln-s \|([^\\]*)\\\*|\\zaln-e\\\*|\\w ([^|\\]+)\|[^\\]*\\w\*', vtext)
    stack, eng, amap = [], [], {}
    global JOIN
    JOIN = {}   # JOIN[pos] = separator between eng[pos-1] and eng[pos] ('' / '-' / ' ')
    last_end = None
    for m in tok:
        if m.group(2) is not None and last_end is not None:
            between = re.sub(r'\\zaln-[se][^\\]*\\\*|\\zaln-e\\\*', '', vtext[last_end:m.start()])
            # words glued by a hyphen/dash with no whitespace (e.g. "non-lying") keep that glue
            JOIN[len(eng)] = between if between and not re.search(r'\s', between) else ' '
        if m.group(2) is not None:
            last_end = m.end()
        if m.group(1) is not None:
            a = m.group(1)
            c = nfc(re.search(r'x-content="([^"]*)"', a).group(1))
            o = int(re.search(r'x-occurrence="(\d+)"', a).group(1))
            stack.append((norm(c), o)); amap.setdefault((norm(c), o), [])
        elif m.group(2) is not None:
            eng.append(m.group(2)); pos = len(eng) - 1
            for k in stack: amap[k].append(pos)
        else:
            stack.pop()
    return eng, amap

def locate(words, quote, occ):
    nw = [norm(w) for w in words]
    parts = [[norm(w) for w in p.split() if norm(w)] for p in quote.split('&')]
    def find(seq, start, n):
        hits = [i for i in range(start, len(nw) - len(seq) + 1) if nw[i:i+len(seq)] == seq]
        return hits[n-1] if len(hits) >= n else None
    idx, pos = [], 0
    for k, seq in enumerate(parts):
        i = find(seq, pos if k else 0, occ if k == 0 else 1)
        if i is None: return None
        idx += list(range(i, i + len(seq))); pos = i + len(seq)
    return idx

def main():
    ult, orig, tsv, ch, v1, v2 = sys.argv[1:7]; ch, v1, v2 = int(ch), int(v1), int(v2)
    U = verses(open(ult, encoding='utf-8').read()); O = verses(open(orig, encoding='utf-8').read())
    res = []
    for line in open(tsv, encoding='utf-8').read().split('\n')[1:]:
        c = line.split('\t')
        if len(c) != 7: continue
        m = re.fullmatch(r'(\d+):(\d+)', c[0])
        if not m or int(m.group(1)) != ch or not (v1 <= int(m.group(2)) <= v2): continue
        v = int(m.group(2)); words = orig_words(O[(ch, v)]); eng, amap = ult_alignment(U[(ch, v)])
        idx = locate(words, c[4], int(c[5]))
        if idx is None:
            res.append(dict(ref=c[0], id=c[1], quote=c[4], error='quote not found')); continue
        nw = [norm(w) for w in words]
        cells, allpos = [], set()
        for i in idx:
            o = nw[:i+1].count(nw[i])
            ps = amap.get((nw[i], o), [])
            allpos |= set(ps)
            cells.append([words[i], ps])
        merged = []  # merge consecutive words aligned to the same English group
        for w, ps in cells:
            if merged and ps and merged[-1][1] == ps: merged[-1][0] += ' ' + w
            else: merged.append([w, ps])
        def eng_text(ps):
            if not ps: return '—'
            ps = sorted(ps); out = eng[ps[0]]
            for a, b in zip(ps, ps[1:]):
                out += (JOIN.get(b, ' ') if b == a + 1 else ' … ') + eng[b]
            return out
        res.append(dict(ref=c[0], id=c[1], quote=c[4], occ=c[5], sref=c[3], note=c[6],
                        cells=[[w, eng_text(ps)] for w, ps in merged], gl_phrase=eng_text(allpos),
                        ult_verse=' '.join(eng)))
    print(json.dumps(res, ensure_ascii=False, indent=1))

main()

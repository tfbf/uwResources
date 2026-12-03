"""Prototype v2 of Option D, in the layout Benjamin edited by hand (XXA ch.4, 2026-11-28):
  \\m / \\v N \\bd ULT c:v\\bd* <ULT verse> / \\b
  \\zqh <ULT phrase> \\zid ID\\zid*          (quote heading: custom style based on s1, left, coloured)
  interlinear table: Greek|Hebrew / Translit. / ULT / UST
  \\m <explanation> \\it (See: \\+jmp <tA title>\\+jmp*)\\it*
  \\tr \\tc1 \\bd Alternate translation:\\bd* \\tc2 “…”
  \\b between notes
usage: gen_optD2.py ULT UST ORIG tn.tsv CH V1 V2 ids|ALL grc|hbo ta_titles_dir"""
import os, re, sys, unicodedata
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from translit import translit

ult_f, ust_f, orig_f, tsv_f, ch, v1, v2, ids, lang, ta_dir = sys.argv[1:11]
ch, v1, v2 = int(ch), int(v1), int(v2)
def nfc(s): return unicodedata.normalize('NFC', s)
SEP = re.compile(r'[\s,.;:·;!?“”"()\[\]—–\-׃־׀]+')
def norm(w): return SEP.sub('', nfc(w).replace("'", '’'))

def verses(text):
    out, chn, vs = {}, None, None
    for p in re.split(r'(\\c \d+|\\v \d+)', text):
        mc = re.fullmatch(r'\\c (\d+)', p); mv = re.fullmatch(r'\\v (\d+)', p)
        if mc: chn = int(mc.group(1)); vs = None
        elif mv: vs = int(mv.group(1)); out[(chn, vs)] = ''
        elif chn and vs: out[(chn, vs)] += p
    return out

def plain(vtext):
    t = re.sub(r'\\zaln-[se][^\\]*\\\*', '', vtext)
    t = re.sub(r'\\w ([^|]*)\|[^\\]*\\w\*', r'\1', t)
    t = re.sub(r'\\ts\\\*', ' ', t); t = re.sub(r'\\f .*?\\f\*', '', t)
    t = re.sub(r'\\(p|q\d?|m|b|s5|d)\b', ' ', t)
    t = re.sub(r'\s+', ' ', t).strip()
    assert '\\' not in t, 'leftover USFM: ' + t
    return t

class Aligned:
    """English words of one verse of an aligned Bible + map (orig word, occurrence) -> English positions."""
    def __init__(self, vtext):
        self.eng, self.amap, self.join = [], {}, {}
        stack, last_end = [], None
        for m in re.finditer(r'\\zaln-s \|([^\\]*)\\\*|\\zaln-e\\\*|\\w ([^|\\]+)\|[^\\]*\\w\*', vtext):
            if m.group(1) is not None:
                a = m.group(1)
                k = (norm(re.search(r'x-content="([^"]*)"', a).group(1)), int(re.search(r'x-occurrence="(\d+)"', a).group(1)))
                stack.append(k); self.amap.setdefault(k, [])
            elif m.group(2) is not None:
                if last_end is not None:
                    between = re.sub(r'\\zaln-[se][^\\]*\\\*|\\zaln-e\\\*', '', vtext[last_end:m.start()])
                    self.join[len(self.eng)] = between if between and not re.search(r'\s', between) else ' '
                self.eng.append(m.group(2)); last_end = m.end()
                for k in stack: self.amap[k].append(len(self.eng) - 1)
            else:
                stack.pop()
    def text(self, ps):
        if not ps: return '—'
        ps = sorted(set(ps)); out = self.eng[ps[0]]
        for a, b in zip(ps, ps[1:]):
            out += (self.join.get(b, ' ') if b == a + 1 else ' … ') + self.eng[b]
        return out

def locate(words, quote, occ):
    nw = [norm(w) for w in words]
    parts = [[norm(w) for w in re.split(r'[\s\u05BE]+', p) if norm(w)] for p in quote.split('&')]
    idx, pos = [], 0
    for k, seq in enumerate(parts):
        hits = [i for i in range(pos if k else 0, len(nw) - len(seq) + 1) if nw[i:i + len(seq)] == seq]
        n = occ if k == 0 else 1
        if len(hits) < n: return None
        i = hits[n - 1]; idx += list(range(i, i + len(seq))); pos = i + len(seq)
    return idx

def ta_title(sref):
    if not sref: return None
    slug = sref.rstrip('/').split('/')[-1]
    p = os.path.join(ta_dir, slug + '.txt')
    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else None

def md(s):
    s = re.sub(r'\*\*(.+?)\*\*', r'\\bd \1\\bd*', s)
    return re.sub(r'\[([^\]]+)\]', r'“\1”', s)

U, T, O = (verses(open(f, encoding='utf-8').read()) for f in (ult_f, ust_f, orig_f))
rows = [l.split('\t') for l in open(tsv_f, encoding='utf-8').read().split('\n')[1:] if l.count('\t') == 6]
keep = None if ids == 'ALL' else set(ids.split(','))
label = 'Greek' if lang == 'grc' else 'Hebrew ←'
out, cur_v, problems = [], None, []
for r in rows:
    m = re.fullmatch(r'(\d+):(\d+)', r[0])
    if not m or int(m.group(1)) != ch or not v1 <= int(m.group(2)) <= v2: continue
    if keep and r[1] not in keep: continue
    v = int(m.group(2))
    words = [nfc(x) for x in re.findall(r'\\w ([^|\\]+)\|', O[(ch, v)])]
    ult, ust = Aligned(U[(ch, v)]), Aligned(T[(ch, v)])
    idx = locate(words, r[4], int(r[5]))
    if idx is None: problems.append(r[1] + ': quote not found'); continue
    nw = [norm(w) for w in words]
    cells = []
    for i in idx:
        key = (nw[i], nw[:i + 1].count(nw[i]))
        cells.append(dict(w=words[i], ult=ult.amap.get(key, []), ust=ust.amap.get(key, [])))
    merged = []      # merge neighbours that share one ULT alignment group
    for c in cells:
        if merged and c['ult'] and merged[-1]['ult'] == c['ult']:
            merged[-1]['w'] += ' ' + c['w']; merged[-1]['ust'] = sorted(set(merged[-1]['ust']) | set(c['ust']))
        else: merged.append(dict(c))
    gl = ult.text([p for c in cells for p in c['ult']])
    if v != cur_v:
        out += (['\\b'] if out else []) + ['\\m', '\\v %d \\bd ULT %d:%d\\bd* %s' % (v, ch, v, plain(U[(ch, v)])), '\\b']; cur_v = v
    else:
        out.append('\\b')
    out.append('\\zqh %s \\zid %s\\zid*' % (gl, r[1]))
    cols = merged[::-1] if lang == 'hbo' else merged
    prev_ust = None; ust_cells = []
    for c in cols:   # UST often aligns a whole group: show it once, mark the rest with ″
        ust_cells.append('″' if c['ust'] and c['ust'] == prev_ust else ust.text(c['ust'])); prev_ust = c['ust']
    out.append('\\tr \\tc1 \\it %s\\it* ' % label + ' '.join('\\tc%d \\zol %s\\zol*' % (k + 2, c['w']) for k, c in enumerate(cols)))
    out.append('\\tr \\tc1 \\it Translit.\\it* ' + ' '.join('\\tc%d \\ztl %s\\ztl*' % (k + 2, ' '.join(translit(x, lang) for x in c['w'].split())) for k, c in enumerate(cols)))
    out.append('\\tr \\tc1 \\it ULT\\it* ' + ' '.join('\\tc%d \\zgl %s\\zgl*' % (k + 2, ult.text(c['ult'])) for k, c in enumerate(cols)))
    out.append('\\tr \\tc1 \\it UST\\it* ' + ' '.join('\\tc%d \\zus %s\\zus*' % (k + 2, u) for k, u in enumerate(ust_cells)))
    note = r[6].replace('\\n', ' ')
    parts = note.split('Alternate translation:')
    see = ta_title(r[3])
    see_txt = ' \\it (See: \\+jmp %s\\+jmp*)\\it*' % see if see else ''
    if r[3] and not see: problems.append(r[1] + ': tA title missing for ' + r[3])
    expl = parts[0].strip() if len(parts) == 2 else note.strip()
    out.append(('\\m ' + md(expl) + see_txt) if expl or see_txt else '\\m')
    if len(parts) == 2:
        out.append('\\tr \\tc1 \\bd Alternate translation:\\bd* \\tc2 ' + md(parts[1].strip()))
for l in out: print(nfc(l))
for p in problems: print('PROBLEM', p, file=sys.stderr)

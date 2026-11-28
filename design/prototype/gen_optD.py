"""Prototype: Option D (interlinear table) USFM for a few notes.
usage: gen_optD.py notes.json ULT.usfm CH ids(comma|ALL) lang(grc|hbo) ta_titles_dir book_title"""
import json, os, re, sys, unicodedata

notes_f, ult_f, ch, ids, lang, ta_dir, book = sys.argv[1:8]
ch = int(ch)
notes = json.load(open(notes_f, encoding='utf-8'))
if ids != 'ALL':
    keep = ids.split(','); notes = [n for n in notes if n['id'] in keep]

ult = open(ult_f, encoding='utf-8').read()
def ult_verse_plain(v):
    i = ult.index('\\c %d\n' % ch); j = ult.index('\\v %d ' % v, i)
    k = re.search(r'\\v %d |\\c %d\n' % (v + 1, ch + 1), ult[j + 1:])
    t = ult[j:j + 1 + k.start()] if k else ult[j:]
    t = re.sub(r'\\zaln-[se][^\\]*\\\*', '', t)
    t = re.sub(r'\\w ([^|]*)\|[^\\]*\\w\*', r'\1', t)
    t = re.sub(r'\\v \d+ ', '', t)
    t = re.sub(r'\\ts\\\*', ' ', t)
    t = re.sub(r'\\(p|q\d?|m|b|s5)\b', ' ', t)
    assert '\\' not in re.sub(r'\\f .*?\\f\*', '', t), 'leftover USFM in ULT verse text: ' + t
    t = re.sub(r'\\f .*?\\f\*', '', t)
    return re.sub(r'\s+', ' ', t).strip()

def ta_title(sref):
    if not sref: return None
    slug = sref.rstrip('/').split('/')[-1]
    p = os.path.join(ta_dir, slug + '.txt')
    return open(p, encoding='utf-8').read().strip() if os.path.exists(p) else slug

def md(s):
    s = re.sub(r'\*\*(.+?)\*\*', r'\\bd \1\\bd*', s)
    s = re.sub(r'\[([^\]]+)\]', r'“\1”', s)   # bracketed alternate translations
    return s

out = []
label_orig = 'Greek' if lang == 'grc' else 'Hebrew ←'
cur_v = None
for n in notes:
    v = int(n['ref'].split(':')[1])
    if v != cur_v:
        out.append('\\m \\v %d \\bd ULT %d:%d\\bd* %s' % (v, ch, v, ult_verse_plain(v)))
        cur_v = v
    out.append('\\li1 \\bd %s\\bd* \\zid %s\\zid*' % (n['gl_phrase'], n['id']))
    cells = n['cells'][::-1] if lang == 'hbo' else n['cells']
    r1 = ['\\tc1 \\it %s\\it*' % label_orig] + ['\\tc%d \\zol %s\\zol*' % (i + 2, c[0]) for i, c in enumerate(cells)]
    r2 = ['\\tc1 \\it ULT\\it*'] + ['\\tc%d \\zgl %s\\zgl*' % (i + 2, c[1]) for i, c in enumerate(cells)]
    out.append('\\tr ' + ' '.join(r1)); out.append('\\tr ' + ' '.join(r2))
    note = n['note'].replace('\\n', ' ')
    parts = note.split('Alternate translation:')
    see = ta_title(n['sref'])
    see_txt = ' \\it (See: %s)\\it*' % see if see else ''
    if len(parts) == 2:
        expl, alt = parts[0].strip(), parts[1].strip()
        if expl: out.append('\\li2 ' + md(expl) + see_txt)
        elif see_txt: out.append('\\li2' + see_txt)
        out.append('\\li3 Alternate translation: ' + md(alt))
    else:
        out.append('\\li2 ' + md(note.strip()) + see_txt)
print('\n'.join(unicodedata.normalize('NFC', l) for l in out))

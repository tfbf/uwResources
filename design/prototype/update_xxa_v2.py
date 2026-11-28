"""Stage (and optionally install) XXA v2: keep the user's current file, replace only the bodies
of chapters 4 and 5 (after each chapter's \\s1 title), extend custom.sty.
usage: update_xxa_v2.py SCRATCH PROJECT_DIR STAGE_DIR expected_xxa_sha expected_sty_sha [--install]"""
import hashlib, os, re, sys, unicodedata
S, proj, stage, h_xxa, h_sty = sys.argv[1:6]
install = '--install' in sys.argv
B = chr(92)
xxa_p, sty_p = os.path.join(proj, '94XXAen_utn.SFM'), os.path.join(proj, 'custom.sty')
def sha(p): return hashlib.sha256(open(p, 'rb').read()).hexdigest()
if sha(xxa_p) != h_xxa or sha(sty_p) != h_sty:
    sys.exit('REFUSING: project files changed since they were read (new manual edits?)')

lines = open(xxa_p, encoding='utf-8').read().replace('\r\n', '\n').rstrip('\n').split('\n')
i4, i5 = lines.index(B + 'c 4'), lines.index(B + 'c 5')
assert lines[i4 + 1].startswith(B + 's1 ') and lines[i5 + 1].startswith(B + 's1 ')
gen4 = open(os.path.join(S, 'optD2_tit.usfm'), encoding='utf-8').read().rstrip('\n').split('\n')
gen5 = open(os.path.join(S, 'optD2_rut.usfm'), encoding='utf-8').read().rstrip('\n').split('\n')
title5 = B + 's1 OPTION D v2: interlinear (Hebrew, columns run right to left), Ruth 1:1-2'
new = lines[:i4 + 2] + gen4 + [B + 'c 5', title5] + gen5
body = unicodedata.normalize('NFC', '\n'.join(new) + '\n')

sty = open(sty_p, encoding='utf-8').read().replace('\r\n', '\n')
add = open(os.path.join(S, 'xxa_src', 'custom_add_v2.sty'), encoding='utf-8').read()
for m in re.findall(r'(?m)^\\Marker (\S+)', add):
    assert (B + 'Marker ' + m + '\n') not in sty, 'style already defined: ' + m
sty = sty.rstrip('\n') + '\n' + add
# allow the note ID inside the quote heading
sty = re.sub(r'(\\Marker zid\n(?:.*\n)*?\\OccursUnder )(.*)', lambda m: m.group(1) + m.group(2) + ' zqh', sty, count=1)

# ---- guardrails ----
known = set(re.findall(r'(?m)^\\Marker (\S+)', open(os.path.join(os.path.dirname(proj), 'usfm.sty'), encoding='utf-8-sig').read()))
known |= set(re.findall(r'(?m)^\\Marker (\S+)', sty))
errs = []
for n, line in enumerate(body.split('\n'), 1):
    for m in re.findall(r'\\\+?([a-z0-9-]+)\*?', line):
        if m not in known: errs.append(f'{n}: unknown marker {m}')
    for m in set(re.findall(r'\\\+?(bd|it|tl|zid|zol|zgl|ztl|zus|jmp) ', line)):
        o = len(re.findall(r'\\\+?%s ' % m, line)); c = len(re.findall(r'\\\+?%s\*' % m, line))
        if o != c: errs.append(f'{n}: unbalanced {m}')
    for bad in ('**', '[[', 'rc://', '](', B + 'n', '<b>', B + 'ts' + B + '*'):
        if bad in line: errs.append(f'{n}: leftover {bad!r}')
    if line.startswith(B + 'tr '):
        cols = [int(x) for x in re.findall(r'\\tc(\d+) ', line)]
        if cols != list(range(1, len(cols) + 1)) or max(cols) > 12: errs.append(f'{n}: bad table columns {cols}')
# every interlinear block has 4 rows with the same number of columns
blocks = re.findall(r'((?:\\tr \\tc1 \\it [^\n]*\n){4})', body)
for b in blocks:
    counts = {len(re.findall(r'\\tc\d+ ', r)) for r in b.strip().split('\n')}
    if len(counts) != 1: errs.append('interlinear rows differ in width: ' + b[:60])
ids = re.findall(r'\\zid (\w+)\\zid\*', body)
print('chapters:', re.findall(r'(?m)^\\c (\d+)', body), '| note IDs:', len(ids), '| interlinear blocks:', len(blocks))
if errs: print('\n'.join(errs)); sys.exit(1)

os.makedirs(stage, exist_ok=True)
crlf = lambda t: t.replace('\n', '\r\n').encode('utf-8')
open(os.path.join(stage, '94XXAen_utn.SFM'), 'wb').write(crlf(body))
open(os.path.join(stage, 'custom.sty'), 'wb').write(crlf(sty))
print('staged in', stage)
if install:
    open(xxa_p, 'wb').write(crlf(body)); open(sty_p, 'wb').write(crlf(sty)); print('installed into', proj)

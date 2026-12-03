import hashlib, os, re, sys, unicodedata
S, proj = sys.argv[1], sys.argv[2]
src = os.path.join(S, 'xxa_src')

def rd(p): return open(p, encoding='utf-8').read()
body = rd(os.path.join(src, '94XXA.usfm')).rstrip('\n') + '\n'
body += '\\c 4\n\\s1 OPTION D: Option B + interlinear (Greek), Titus 1:1-2\n' + rd(os.path.join(S, 'optD_tit.usfm')).rstrip('\n') + '\n'
body += '\\c 5\n\\s1 OPTION D: Option B + interlinear (Hebrew, columns run right to left), Ruth 1:1-2\n' + rd(os.path.join(S, 'optD_rut.usfm')).rstrip('\n') + '\n'
body = unicodedata.normalize('NFC', body)
sty = rd(os.path.join(src, 'custom.sty'))

# ---- guardrails (prototype of validate.py) ----
known = set()
for f in (os.path.join(os.path.dirname(proj), 'usfm.sty'),):
    known |= set(re.findall(r'^\\Marker (\S+)', open(f, encoding='utf-8-sig').read(), re.M))
known |= set(re.findall(r'^\\Marker (\S+)', sty, re.M))
errs = []
for n, line in enumerate(body.split('\n'), 1):
    for m in re.findall(r'\\([a-z0-9-]+)\*?', line):
        if m not in known: errs.append(f'{n}: unknown marker \\{m}')
    for m in set(re.findall(r'\\(bd|it|tl|zid|zol|zgl) ', line)):
        if line.count('\\%s ' % m) != line.count('\\%s*' % m): errs.append(f'{n}: unbalanced \\{m}')
    for bad in ('**', '[[', 'rc://', '](', '\\n', '<b>', '\\ts\\*'):
        if bad in line: errs.append(f'{n}: leftover {bad!r}')
ids = re.findall(r'\\zid (\w+)\\zid\*', body)
print('notes with IDs:', len(ids), 'lines:', body.count('\n'))
if errs:
    print('\n'.join(errs)); sys.exit(1)

# ---- install only if project files are exactly what we wrote last time ----
def crlf(t): return t.replace('\r\n', '\n').replace('\n', '\r\n').encode('utf-8')
expected_prev = {'94XXAen_utn.SFM': sys.argv[3], 'custom.sty': sys.argv[4]}
for fn, h in expected_prev.items():
    cur = hashlib.sha256(open(os.path.join(proj, fn), 'rb').read()).hexdigest()
    if cur != h: print('REFUSING: %s changed since last write' % fn); sys.exit(2)
open(os.path.join(proj, '94XXAen_utn.SFM'), 'wb').write(crlf(body))
open(os.path.join(proj, 'custom.sty'), 'wb').write(crlf(sty))
print('installed')

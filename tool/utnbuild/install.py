"""Copy a validated build into the Paratext project (guardrail Q12).

Refuses unless:
  - Paratext is not running
  - the last build PASSED and the files in build/ are exactly the ones the report describes
  - every book file about to be replaced is either new, or unchanged since utnbuild last installed it
    (so manual edits made in Paratext are never overwritten silently)
  - the new custom.sty still defines every marker the project's current custom.sty defines
Before writing, the files that will change are copied to backups/<timestamp>/.
Settings.xml: only the BooksPresent flags of the installed books are switched on."""
import datetime, hashlib, json, os, re, shutil, subprocess, sys

def _sha(p):
    with open(p, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

def book_index(fn):
    """BooksPresent position (1-based) of a Paratext book file: 01GEN..39MAL -> 1..39, 41MAT.. -> 40.., 94XXA -> 93;
    A0FRT -> 100 (as Paratext itself recorded it in the ULB project)"""
    if fn[:2] == 'A0': return 100
    n = int(fn[:2]); return n if n < 41 else n - 1

def paratext_running():
    out = subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()
    return 'paratext' in out

def install(cfg, root, lang):
    proj_dir = cfg['project']['paratext']
    proj = cfg['project']['name']
    build_dir = os.path.join(root, 'build', lang, proj)
    lock = json.load(open(os.path.join(root, 'sources', 'lock.json'), encoding='utf-8'))
    rep = json.load(open(os.path.join(root, 'reports', lang, lock['tn']['tag'], 'build_report.json'), encoding='utf-8'))
    record_p = os.path.join(root, 'build', lang, 'install_record.json')
    record = json.load(open(record_p, encoding='utf-8')) if os.path.exists(record_p) else {}

    if paratext_running(): print('REFUSED: close Paratext first.'); return False
    if not rep['passed']: print('REFUSED: the last build did not pass validation.'); return False
    files = []
    for b in rep['books']:
        p = os.path.join(build_dir, b['file'])
        with open(p, 'rb') as f: text = f.read().decode('utf-8').replace('\r\n', '\n')
        if hashlib.sha256(text.encode('utf-8')).hexdigest() != b['sha256']:
            print(f'REFUSED: {b["file"]} differs from the validated build; rebuild first.'); return False
        files.append(b['file'])
    for fn in files:
        target = os.path.join(proj_dir, fn)
        if os.path.exists(target) and record.get(fn) != _sha(target):
            print(f'REFUSED: {fn} in the project was changed after the last install (manual edits?). '
                  f'Compare it with build/ and resolve first.'); return False
    new_sty = open(os.path.join(build_dir, 'custom.sty'), encoding='utf-8').read()
    cur_sty_p = os.path.join(proj_dir, 'custom.sty')
    if os.path.exists(cur_sty_p):
        have = set(re.findall(r'(?m)^\\Marker (\S+)', open(cur_sty_p, encoding='utf-8-sig').read()))
        new = set(re.findall(r'(?m)^\\Marker (\S+)', new_sty))
        if have - new:
            print(f'REFUSED: new custom.sty would drop markers {sorted(have - new)}'); return False

    stamp = datetime.datetime.now().strftime('%Y%m%d-%H%M%S')
    bak = os.path.join(root, 'backups', proj, stamp)
    os.makedirs(bak)
    for fn in files + ['custom.sty', 'Settings.xml']:
        if os.path.exists(os.path.join(proj_dir, fn)): shutil.copy2(os.path.join(proj_dir, fn), bak)

    for fn in files + ['custom.sty']:
        shutil.copyfile(os.path.join(build_dir, fn), os.path.join(proj_dir, fn))
        record[fn] = _sha(os.path.join(proj_dir, fn))

    # Settings.xml: switch on BooksPresent for the installed books
    sp = os.path.join(proj_dir, 'Settings.xml')
    raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
    m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s)
    bits = list(m.group(1)) if m else ['0'] * 123
    for fn in files:
        n = int(fn[:2]); n = n if n < 41 else n - 1           # Paratext file number -> canonical book number
        bits[n - 1] = '1'
    new_bp = '<BooksPresent>' + ''.join(bits) + '</BooksPresent>'
    s = s.replace(m.group(0), new_bp) if m else s.replace('</ScriptureText>', '  ' + new_bp + '\n</ScriptureText>')
    open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))

    json.dump(record, open(record_p, 'w', encoding='utf-8'), indent=1)
    print(f'Installed {", ".join(files)} + custom.sty into {proj_dir}')
    print(f'Backup of replaced files: {bak}')
    print('Next: open Paratext, run Basic Checks (Markers, Chapter/Verse numbers, Characters), review, then Send/Receive.')
    return True


def install_files(root, proj_dir, build_dir, state):
    """Install a validated article build (en_uta / en_utw). Same guardrails as install():
    Paratext closed, build PASSED and unchanged since validation, no manual edits overwritten (install record),
    custom.sty keeps every existing marker, backup first, BooksPresent switched on for the installed books."""
    proj = os.path.basename(os.path.normpath(proj_dir))
    record_p = os.path.join(build_dir, 'install_record.json')
    record = json.load(open(record_p, encoding='utf-8')) if os.path.exists(record_p) else {}
    if paratext_running(): print('REFUSED: close Paratext first.'); return False
    if not state['passed']: print('REFUSED: the last build did not pass validation.'); return False
    for fn, meta in state['files'].items():
        with open(os.path.join(build_dir, fn), 'rb') as f: text = f.read().decode('utf-8').replace('\r\n', '\n')
        if hashlib.sha256(text.encode('utf-8')).hexdigest() != meta['sha']:
            print(f'REFUSED: {fn} differs from the validated build; rebuild first.'); return False
        target = os.path.join(proj_dir, fn)
        if os.path.exists(target) and record.get(fn) != _sha(target):
            print(f'REFUSED: {fn} in {proj} was changed after the last install (manual edits?).'); return False
    has_sty = os.path.exists(os.path.join(build_dir, 'custom.sty'))   # plain Bibles (en_ult, ust) have none
    cur_sty_p = os.path.join(proj_dir, 'custom.sty')
    if has_sty and os.path.exists(cur_sty_p):
        new_sty = open(os.path.join(build_dir, 'custom.sty'), encoding='utf-8').read()
        have = set(re.findall(r'(?m)^\\Marker (\S+)', open(cur_sty_p, encoding='utf-8-sig').read()))
        if have - set(re.findall(r'(?m)^\\Marker (\S+)', new_sty)):
            print('REFUSED: new custom.sty would drop markers'); return False
    sty = ['custom.sty'] if has_sty else []
    bak = os.path.join(root, 'backups', proj, datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    os.makedirs(bak)
    for fn in list(state['files']) + ['custom.sty', 'Settings.xml']:
        if os.path.exists(os.path.join(proj_dir, fn)): shutil.copy2(os.path.join(proj_dir, fn), bak)
    for fn in list(state['files']) + sty:
        shutil.copyfile(os.path.join(build_dir, fn), os.path.join(proj_dir, fn))
        record[fn] = _sha(os.path.join(proj_dir, fn))
    sp = os.path.join(proj_dir, 'Settings.xml')
    raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
    m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s)
    bits = list(m.group(1)) if m else ['0'] * 123
    for fn in state['files']:
        bits[book_index(fn) - 1] = '1'
    bp = '<BooksPresent>' + ''.join(bits) + '</BooksPresent>'
    s = s.replace(m.group(0), bp) if m else s.replace('</ScriptureText>', '  ' + bp + '\r\n</ScriptureText>')
    open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))
    json.dump(record, open(record_p, 'w', encoding='utf-8'), indent=1)
    print(f'Installed {len(state["files"])} files{" + custom.sty" if has_sty else ""} into {proj_dir}')
    print(f'Backup: {bak}')
    return True

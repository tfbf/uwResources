"""Remove the design/test materials from the Paratext projects (approved by Benjamin 2026-11-28):
  en_utn: book XXA (format options ch.1-5, link tests ch.6-7) + its .BAK, BooksPresent flag for XXA (book 93)
  en_uta: book XXA (link-test targets), BooksPresent flag, test term list ProjectBiblicalTerms.xml (variant B)
  en_utw: test term list ProjectBiblicalTerms.xml (variant A)
Everything removed is first copied to tools/backups/test_materials/<time>/<project>/.
Refuses if Paratext is running or if any project's Settings.xml still uses an en_uta/en_utw term list.
usage: remove_test_materials.py PARATEXT_PROJECTS_DIR UTN_ROOT"""
import datetime, glob, os, re, shutil, subprocess, sys
pt, utn = sys.argv[1], sys.argv[2]
if 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower():
    sys.exit('REFUSED: close Paratext first')
for s in glob.glob(os.path.join(pt, '*', 'Settings.xml')):
    if re.search(r'Project:en_ut[aw]:', open(s, encoding='utf-8-sig', errors='replace').read()):
        sys.exit(f'REFUSED: {s} still uses an en_uta/en_utw term list')

remove = {'en_utn': ['94XXAen_utn.SFM', '94XXAen_utn.SFM.BAK'],
          'en_uta': ['94XXAen_uta.SFM', 'ProjectBiblicalTerms.xml'],
          'en_utw': ['ProjectBiblicalTerms.xml']}
xxa_flag_off = ['en_utn', 'en_uta']
bak = os.path.join(utn, 'backups', 'test_materials', datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
for proj, files in remove.items():
    d = os.path.join(bak, proj); os.makedirs(d, exist_ok=True)
    for fn in files + (['Settings.xml'] if proj in xxa_flag_off else []):
        p = os.path.join(pt, proj, fn)
        if os.path.exists(p): shutil.copy2(p, d)
for proj, files in remove.items():
    for fn in files:
        p = os.path.join(pt, proj, fn)
        if os.path.exists(p): os.remove(p); print(f'removed {proj}/{fn}')
for proj in xxa_flag_off:
    sp = os.path.join(pt, proj, 'Settings.xml')
    raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
    m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s)
    if m:
        bits = list(m.group(1)); bits[93 - 1] = '0'
        s = s.replace(m.group(0), '<BooksPresent>' + ''.join(bits) + '</BooksPresent>')
        open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))
        print(f'{proj}: XXA flag switched off; books now {[i + 1 for i, c in enumerate(bits) if c == "1"]}')
print('backup:', bak)

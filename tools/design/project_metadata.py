"""Set FullName and Copyright of the unfoldingWord Paratext projects (Paratext must be closed).

  python -I -X utf8 design/project_metadata.py          # show what would change
  python -I -X utf8 design/project_metadata.py apply    # change it (Settings.xml backed up first)

Only <FullName> and <Copyright> are touched. The version is deliberately not in the copyright line (it would go stale);
each book's \\id line records the release it was built from."""
import datetime, html, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PT = 'C:/My Paratext 9 Projects'
LIC = 'Licensed under CC BY-SA 4.0 (creativecommons.org/licenses/by-sa/4.0). Converted for Paratext from'

PROJECTS = {
    'en_utn':   ('unfoldingWord® Translation Notes',
                 f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_tn, with en_ult, en_ust, UGNT and UHB (git.door43.org/unfoldingWord).'),
    'en_uta':   ('unfoldingWord® Translation Academy', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_ta (git.door43.org/unfoldingWord).'),
    'en_utw':   ('unfoldingWord® Translation Words', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_tw (git.door43.org/unfoldingWord).'),
    'en_utq':   ('unfoldingWord® Translation Questions', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_tq (git.door43.org/unfoldingWord).'),
    'en_ult':   ('unfoldingWord® Literal Text', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_ult, word alignment removed (git.door43.org/unfoldingWord).'),
    'en_ust':   ('unfoldingWord® Simplified Text', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_ust, word alignment removed (git.door43.org/unfoldingWord).'),
    'en_uta_d': ('unfoldingWord® Translation Academy (dictionary)', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_ta (git.door43.org/unfoldingWord).'),
    'en_utw_d': ('unfoldingWord® Translation Words (dictionary)', f'© unfoldingWord® (unfoldingWord.org). {LIC} unfoldingWord en_tw (git.door43.org/unfoldingWord).'),
}

def main(apply):
    if apply and 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower():
        print('REFUSED: close Paratext first.'); return 1
    bak = os.path.join(ROOT, 'backups', 'metadata-' + datetime.datetime.now().strftime('%Y%m%d-%H%M%S'))
    for p, (full, copyright) in PROJECTS.items():
        sp = os.path.join(PT, p, 'Settings.xml')
        raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
        new = s
        old = re.search(r'<Copyright>(.*?)</Copyright>', s, re.S)
        tail = old.group(1).split('\n', 1)[1] if old and '\n' in old.group(1) else ''
        if tail.strip():                  # keep everything after the first line (adaptation credits) as it is
            copyright = copyright + '\n' + html.unescape(tail)
        for tag, val in (('FullName', full), ('Copyright', copyright)):
            el = f'<{tag}>{html.escape(val, quote=False)}</{tag}>'
            if re.search(rf'<{tag}>.*?</{tag}>|<{tag} */>', new, re.S):
                new = re.sub(rf'<{tag}>.*?</{tag}>|<{tag} */>', lambda m: el, new, count=1, flags=re.S)
            else:
                new = new.replace('</ScriptureText>', f'  {el}\n</ScriptureText>')
        old_full = re.search(r'<FullName>(.*?)</FullName>', s, re.S)
        old_c = re.search(r'<Copyright>(.*?)</Copyright>', s, re.S)
        print(f'{p}:\n   name: {old_full.group(1) if old_full else "-"}  ->  {full}\n   copyright: {(old_c.group(1) if old_c else "-")[:60]}  ->  {copyright[:60]}…')
        if apply and new != s:
            os.makedirs(os.path.join(bak, p), exist_ok=True); shutil.copy2(sp, os.path.join(bak, p))
            open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + new.encode('utf-8'))
            from xml.dom import minidom; minidom.parse(sp)
    if apply: print('backup:', bak)
    return 0

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:2] == ['apply']))

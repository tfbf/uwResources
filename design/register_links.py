"""Temporary XXF book in en_utq with links that open the XML dictionaries as ordinary project windows
(the only way found so far to reach their Project Properties / registration in Paratext 9.5).

  python -I -X utf8 design/register_links.py install   # Paratext closed
  python -I -X utf8 design/register_links.py remove    # Paratext closed"""
import datetime, os, re, shutil, subprocess, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UTQ = 'C:/My Paratext 9 Projects/en_utq'
FN = '99XXFen_utq.SFM'
TAG = 'register_links.py'
B = chr(92)

def running():
    return 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower()

def set_bit(on):
    sp = os.path.join(UTQ, 'Settings.xml')
    raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
    m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s); bits = list(m.group(1)); bits[97] = '1' if on else '0'
    s = s.replace(m.group(0), '<BooksPresent>' + ''.join(bits) + '</BooksPresent>')
    open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))

def install():
    if running(): print('REFUSED: close Paratext first.'); return 1
    p = os.path.join(UTQ, FN)
    if os.path.exists(p) and TAG not in open(p, encoding='utf-8').read():
        print('REFUSED: en_utq already has an XXF book that is not this one.'); return 1
    bak = os.path.join(ROOT, 'backups', 'en_utq', datetime.datetime.now().strftime('%Y%m%d-%H%M%S') + '-register')
    os.makedirs(bak); shutil.copy2(os.path.join(UTQ, 'Settings.xml'), bak)
    lines = [f'{B}id XXF Temporary links for registering the dictionaries (remove with design/{TAG} remove)',
             f'{B}usfm 3.0', f'{B}h Register dictionaries', f'{B}mt1 Register dictionaries', f'{B}c 1', f'{B}p',
             f'{B}v 1 Translation Academy dictionary: {B}jmp en_uta_d|link-href="prj:en_uta_d"{B}jmp*',
             f'{B}v 2 Translation Words dictionary: {B}jmp en_utw_d|link-href="prj:en_utw_d"{B}jmp*',
             f'{B}v 3 Click a link; in the window that opens use the project menu: Project properties and settings > Register.']
    with open(p, 'w', encoding='utf-8', newline='\r\n') as f: f.write('\n'.join(lines) + '\n')
    set_bit(True); print('added XXF to en_utq; Settings backup:', bak); return 0

def remove():
    if running(): print('REFUSED: close Paratext first.'); return 1
    p = os.path.join(UTQ, FN)
    if os.path.exists(p) and TAG in open(p, encoding='utf-8').read():
        os.remove(p); set_bit(False); print('removed XXF from en_utq')
    for extra in (p + '.BAK',):
        if os.path.exists(extra) and TAG in open(extra, encoding='utf-8').read(): os.remove(extra)
    return 0

if __name__ == '__main__':
    sys.exit(install() if sys.argv[1:2] == ['install'] else remove() if sys.argv[1:2] == ['remove'] else print(__doc__) or 2)

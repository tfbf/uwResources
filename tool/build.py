"""utnbuild command line.

  python -I -X utf8 tool/build.py fetch    [--config config/en.toml]
  python -I -X utf8 tool/build.py build    [--config ...] [--books TIT,RUT]
  python -I -X utf8 tool/build.py install  [--config ...]   (copies a validated build into Paratext)
"""
import argparse, os, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('cmd', choices=['fetch', 'build', 'install'])
    ap.add_argument('--config', default=os.path.join(ROOT, 'config', 'en.toml'))
    ap.add_argument('--books')
    a = ap.parse_args()
    cfg = tomllib.load(open(a.config, 'rb'))
    lang = os.path.splitext(os.path.basename(a.config))[0]
    sources = os.path.join(ROOT, 'sources')
    if a.cmd == 'fetch':
        from utnbuild.fetch import fetch
        fetch(cfg, sources)
    elif a.cmd == 'build':
        from utnbuild.pipeline import build
        books = a.books.split(',') if a.books else cfg['build']['books']
        if books == ['ALL']:
            from utnbuild.pipeline import BOOKNUM
            import glob, json
            lock = json.load(open(os.path.join(sources, 'lock.json'), encoding='utf-8'))
            tn = os.path.join(sources, lock['tn']['dir'])
            books = sorted((os.path.basename(p)[3:6] for p in glob.glob(os.path.join(tn, 'tn_*.tsv'))), key=BOOKNUM.get)
        ok = build(cfg, ROOT, lang, books)
        sys.exit(0 if ok else 1)
    elif a.cmd == 'install':
        from utnbuild.install import install
        sys.exit(0 if install(cfg, ROOT, lang) else 1)

if __name__ == '__main__':
    main()

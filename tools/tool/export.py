"""Export the validated builds as sibling folders of tools/ in the repository (en_utn/, en_uta/, …, en_utw_d/).

  python -I -X utf8 tool/export.py          # all projects
  python -I -X utf8 tool/export.py en_utq   # some

Refuses a project unless its last build PASSED and every file is byte-for-byte the file that was validated
(same hashes the installers check). Only content files are exported: book files, custom.sty, and the dictionary
data/index/view files. Paratext-owned files (Settings.xml with registry IDs, user access, licence) never are:
the projects are shared through Paratext Send/Receive; these folders are for reading, diffing releases and reuse.
Each folder gets a README naming the exact source releases. Files no longer produced are removed from the folder."""
import hashlib, json, os, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))          # tools/
REPO = os.path.dirname(ROOT)
CREDIT = 'Adapted for Paratext by TFBF volunteers'

PROJECTS = {   # name: (full name, what, lock keys it is built from)
    'en_utn':   ('unfoldingWord® Translation Notes', 'Verse-by-verse translation notes with the quoted ULT phrase, a Greek/Hebrew interlinear (with transliteration, ULT and UST) and links to Translation Academy.', ['tn', 'ult', 'ust', 'ugnt', 'uhb', 'ta', 'tw']),
    'en_uta':   ('unfoldingWord® Translation Academy', 'Translation Academy articles as extra books (XXA translate, XXB checking, XXC intro/process), one article per chapter.', ['ta', 'tw']),
    'en_utw':   ('unfoldingWord® Translation Words', 'Translation Words articles as extra books (XXA key terms, XXB names, XXC other terms), one article per chapter.', ['tw', 'ta']),
    'en_utq':   ('unfoldingWord® Translation Questions', 'Comprehension questions and answers under each verse.', ['tq', 'ult']),
    'en_ult':   ('unfoldingWord® Literal Text', 'The ULT with the word-alignment layer removed (front matter as FRT).', ['ult']),
    'en_ust':   ('unfoldingWord® Simplified Text', 'The UST with the word-alignment layer removed.', ['ust']),
    'en_uta_d': ('unfoldingWord® Translation Academy (dictionary)', 'Translation Academy as a Paratext XML dictionary (searchable entries, verse links).', ['ta', 'tw', 'ult', 'ust']),
    'en_utw_d': ('unfoldingWord® Translation Words (dictionary)', 'Translation Words as a Paratext XML dictionary (searchable entries, verse links).', ['tw', 'ta', 'ult', 'ust']),
}
NOT_EXPORTED = {'Settings.xml', 'BookNames.xml', 'CommentTags.xml', 'en.ldml', 'build_state.json'}

def text_sha(p):
    with open(p, 'rb') as f: return hashlib.sha256(f.read().decode('utf-8').replace('\r\n', '\n').encode('utf-8')).hexdigest()

def file_sha(p):
    with open(p, 'rb') as f: return hashlib.sha256(f.read()).hexdigest()

def validated_files(name, lock):
    """[(file name, source path)] or raises SystemExit with the reason"""
    b = os.path.join(ROOT, 'build', 'en', name)
    if name == 'en_utn':
        rep = json.load(open(os.path.join(ROOT, 'reports', 'en', lock['tn']['tag'], 'build_report.json'), encoding='utf-8'))
        if not rep['passed']: raise SystemExit(f'{name}: last build did not pass')
        out = []
        for bk in rep['books']:
            p = os.path.join(b, bk['file'])
            if text_sha(p) != bk['sha256']: raise SystemExit(f'{name}: {bk["file"]} differs from the validated build')
            out.append((bk['file'], p))
        return out + [('custom.sty', os.path.join(b, 'custom.sty'))]
    st = json.load(open(os.path.join(b, 'build_state.json'), encoding='utf-8'))
    if not st['passed']: raise SystemExit(f'{name}: last build did not pass')
    out = []
    for fn, meta in st['files'].items():
        p = os.path.join(b, fn)
        ok = (file_sha(p) == meta) if isinstance(meta, str) else (text_sha(p) == meta['sha'])
        if not ok: raise SystemExit(f'{name}: {fn} differs from the validated build')
        if fn not in NOT_EXPORTED: out.append((fn, p))
    if os.path.exists(os.path.join(b, 'custom.sty')) and not any(f == 'custom.sty' for f, _ in out):
        out.append(('custom.sty', os.path.join(b, 'custom.sty')))
    return out

def readme(name, lock, files):
    full, what, keys = PROJECTS[name]
    src = '\n'.join(f'| {k} | [{lock[k]["repo"]}](https://git.door43.org/{lock[k]["repo"]}) | {lock[k]["tag"]} | `{lock[k]["commit"][:10]}` |'
                    for k in keys if k in lock)
    books = sum(1 for f, _ in files if f.upper().endswith('.SFM'))
    kind = f'{books} book files' if books else 'XML dictionary files'
    return (f'# {name}: {full}\n\n{what}\n\n'
            f'This folder is the validated build that is installed into the Paratext project **{name}** ({kind}). '
            f'Get the project itself through Paratext Send/Receive; these files are for reading, comparing releases and reuse. '
            f'They are written by `tools/tool/export.py` only after a build passed all its checks. Do not edit them here: '
            f'corrections go into the build (see [tools/README.md](../tools/README.md)).\n\n'
            f'## Sources\n\n| | Repository | Release | Commit |\n|---|---|---|---|\n{src}\n\n'
            f'## Licence\n\n© unfoldingWord® (unfoldingWord.org), [CC BY-SA 4.0](../LICENSE.md). {CREDIT}.\n')

def main(names):
    lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
    names = names or list(PROJECTS)
    for name in names:
        files = validated_files(name, lock)
        dst = os.path.join(REPO, name); os.makedirs(dst, exist_ok=True)
        keep = {f for f, _ in files} | {'README.md'}
        for old in os.listdir(dst):
            if old not in keep: os.remove(os.path.join(dst, old))
        for fn, src in files:
            with open(src, 'rb') as a, open(os.path.join(dst, fn), 'wb') as b: b.write(a.read())
        with open(os.path.join(dst, 'README.md'), 'w', encoding='utf-8', newline='\n') as f: f.write(readme(name, lock, files))
        print(f'{name}: {len(files)} files -> {dst}')

if __name__ == '__main__':
    main(sys.argv[1:])

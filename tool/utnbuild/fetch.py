"""Download pinned source releases from git.door43.org and record exactly what was fetched (guardrail Q1).

Each source is stored read-only under sources/<owner>_<repo>@<tag>/ and described in sources/lock.json
(tag, commit SHA, archive SHA-256, manifest version). Existing sources are re-verified, never silently replaced."""
import hashlib, io, json, os, shutil, sys, time, urllib.request, zipfile

API = 'https://git.door43.org/api/v1'
UA = {'User-Agent': 'utnbuild/0.1'}

def _get(url):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=300) as r:
        return r.read()

def tag_commit(repo, tag):
    data = json.loads(_get(f'{API}/repos/{repo}/tags/{tag}'))
    return data['commit']['sha']

def manifest_version(folder):
    p = os.path.join(folder, 'manifest.yaml')
    if not os.path.exists(p): return None
    # the resource's own version is dublin_core.version: exactly two spaces of indentation
    # (deeper "version:" lines belong to dublin_core.source entries)
    for line in open(p, encoding='utf-8'):
        if line.startswith('  version:'):
            return line.split(':', 1)[1].strip().strip('\'"')
    return None

def fetch(cfg, sources_dir):
    os.makedirs(sources_dir, exist_ok=True)
    lock_p = os.path.join(sources_dir, 'lock.json')
    lock = json.load(open(lock_p, encoding='utf-8')) if os.path.exists(lock_p) else {}
    for key, src in cfg['sources'].items():
        repo, tag = src['repo'], src['tag']
        name = repo.replace('/', '_') + '@' + tag
        dest = os.path.join(sources_dir, name)
        sha = tag_commit(repo, tag)
        if os.path.isdir(dest) and lock.get(key, {}).get('dir') == name:
            if lock[key]['commit'] != sha:
                sys.exit(f'Q1 FAIL: {repo}@{tag} now points to {sha}, but {lock[key]["commit"]} was fetched. '
                         f'The tag was moved upstream; investigate before rebuilding.')
            lock[key]['manifest_version'] = manifest_version(dest)
            json.dump(lock, open(lock_p, 'w', encoding='utf-8'), indent=2)
            print(f'  {key:5} {repo}@{tag} already present ({sha[:10]})')
            continue
        print(f'  {key:5} downloading {repo}@{tag} ...', flush=True)
        blob = _get(f'https://git.door43.org/{repo}/archive/{tag}.zip')
        tmp = dest + '.part'
        shutil.rmtree(tmp, ignore_errors=True)
        with zipfile.ZipFile(io.BytesIO(blob)) as z:
            for info in z.infolist():                       # refuse path traversal in archive members
                target = os.path.realpath(os.path.join(tmp, info.filename))
                if not target.startswith(os.path.realpath(tmp) + os.sep) and target != os.path.realpath(tmp):
                    sys.exit(f'Q1 FAIL: unsafe path in archive: {info.filename}')
            z.extractall(tmp)
        inner = [d for d in os.listdir(tmp) if os.path.isdir(os.path.join(tmp, d))]
        if len(inner) != 1: sys.exit(f'Q1 FAIL: unexpected archive layout for {repo}')
        shutil.rmtree(dest, ignore_errors=True)
        for attempt in range(10):          # Windows: antivirus/indexer may briefly lock fresh files
            try:
                os.replace(os.path.join(tmp, inner[0]), dest); break
            except PermissionError:
                if attempt == 9: raise
                time.sleep(2)
        shutil.rmtree(tmp, ignore_errors=True)
        lock[key] = dict(repo=repo, tag=tag, commit=sha, dir=name,
                         archive_sha256=hashlib.sha256(blob).hexdigest(),
                         manifest_version=manifest_version(dest))
        json.dump(lock, open(lock_p, 'w', encoding='utf-8'), indent=2)
    # tag vs manifest version check (tN/ULT/UST/tA/tW use "92" for tag "v92")
    for key, e in lock.items():
        mv = e.get('manifest_version')
        if mv and e['tag'].lstrip('v') != mv.lstrip('v'):
            print(f'  WARNING Q1: {key} tag {e["tag"]} but manifest says version {mv}')
    return lock

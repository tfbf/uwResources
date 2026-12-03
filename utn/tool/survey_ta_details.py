"""Exact inventories for the tA conversion: HTML tags, literal backslashes (USFM samples), link forms, toc coverage."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
ta = os.path.join(ROOT, 'sources', lock['ta']['dir'])
tags, links, bs, imgs = collections.Counter(), collections.Counter(), [], []
for f in sorted(glob.glob(os.path.join(ta, '*', '*', '01.md'))):
    rel = os.path.relpath(os.path.dirname(f), ta).replace(os.sep, '/')
    body = open(f, encoding='utf-8').read()
    for m in re.findall(r'<(/?[a-zA-Z][a-zA-Z0-9]*)[^>]*>', body): tags[m.lower()] += 1
    for m in re.findall(r'<[^>\s]+@[^>\s]+>|<https?://[^>]+>', body): tags['autolink ' + m[:30]] += 1
    for m in re.findall(r'\]\(([^)]*)\)', body): links[re.sub(r'[a-z0-9-]+/01\.md', 'X/01.md', m) if not m.startswith('http') else 'http…'] += 1
    for m in re.findall(r'\[\[(rc://[^\]]*)\]\]', body): links[re.sub(r'/[^/]+$', '/X', m)] += 1
    for i, line in enumerate(body.split('\n')):
        if '\\' in line and not re.fullmatch(r'.*\\\[\^?\d\\\].*', line): bs.append(f'{rel}:{i + 1}: {line.strip()[:90]}')
    for m in re.findall(r'!\[[^\]]*\]\([^)]*\)', body): imgs.append(f'{rel}: {m[:100]}')
print('HTML tags:', dict(tags.most_common()))
print('link forms:', dict(links.most_common()))
print(f'lines with a backslash ({len(bs)}):'); [print('  ', x) for x in bs[:25]]
print('images:'); [print('  ', x) for x in imgs]
# toc coverage
for man in ('intro', 'process', 'translate', 'checking'):
    toc = open(os.path.join(ta, man, 'toc.yaml'), encoding='utf-8').read()
    in_toc = re.findall(r'link:\s*(\S+)', toc)
    dirs = sorted(os.path.basename(os.path.dirname(p)) for p in glob.glob(os.path.join(ta, man, '*', '01.md')))
    print(f'{man}: {len(dirs)} article folders, {len(in_toc)} toc links, not in toc: {sorted(set(dirs) - set(in_toc))}, '
          f'toc links without folder: {sorted(set(in_toc) - set(dirs))}, duplicate toc links: {[k for k, c in collections.Counter(in_toc).items() if c > 1]}')

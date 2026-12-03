"""Inventory of Markdown features in en_tw articles (to design the tW -> USFM conversion)."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
tw = os.path.join(ROOT, 'sources', lock['tw']['dir'])
feat, ex = collections.Counter(), collections.defaultdict(list)
heads, links = collections.Counter(), collections.Counter()
def hit(k, s, f):
    feat[k] += 1
    if len(ex[k]) < 2: ex[k].append(f'{f}: {s.strip()[:110]}')
for p in sorted(glob.glob(os.path.join(tw, 'bible', '*', '*.md'))):
    f = os.path.relpath(p, tw).replace(os.sep, '/')
    text = open(p, encoding='utf-8').read()
    first = text.split('\n', 1)[0]
    if not first.startswith('# '): hit('first line not "# title"', first, f)
    for line in text.split('\n')[1:]:
        m = re.match(r'(#+)\s+(.*)', line)
        if m: heads[f'h{len(m.group(1))} {m.group(2).strip()[:40]}'] += 1
        if re.match(r'\s*>', line): hit('blockquote', line, f)
        if re.match(r'\s{2,}[*+-]\s', line): hit('bullet indented', line, f)
        if re.match(r'\s*\|', line): hit('table', line, f)
        if re.match(r'\s*\d+\.\s', line): hit('numbered', line, f)
    for m in re.findall(r'\]\(([^)]*)\)', text):
        links[re.sub(r'/[^/]+$', '/X', re.sub(r'\d+', 'N', m))] += 1
    for m in re.findall(r'\[\[(rc://[^\]]*)\]\]', text): links[re.sub(r'/[^/]+$', '/X', m)] += 1
    for k, rx in {'bold': r'\*\*[^*]+\*\*', 'italic _x_/__x__': r'(?<!\w)__?[^_\s][^_]*__?(?!\w)', 'html': r'<[a-zA-Z/][^>]*>',
                  'backslash': r'\\', 'bare url': r'(?<!\()https?://\S+', 'image': r'!\[', 'brace': r'\{'}.items():
        for m in re.finditer(rx, text): hit(k, text[max(0, m.start() - 25):m.end() + 25].replace('\n', '⏎'), f)
print('headings (most common):'); [print(f'  {n:5} {k}') for k, n in heads.most_common(22)]
print('link forms:'); [print(f'  {n:6} {k}') for k, n in links.most_common(25)]
for k, n in feat.most_common():
    print(f'{n:6}  {k}'); [print('          ' + e) for e in ex[k]]

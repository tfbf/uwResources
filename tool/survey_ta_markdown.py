"""Inventory of Markdown features in en_ta articles (to design the tA -> USFM conversion)."""
import collections, glob, json, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
lock = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
ta = os.path.join(ROOT, 'sources', lock['ta']['dir'])
feat, ex = collections.Counter(), collections.defaultdict(list)
def hit(k, s, f):
    feat[k] += 1
    if len(ex[k]) < 3: ex[k].append(f'{f}: {s.strip()[:110]}')
for man in ('intro', 'process', 'translate', 'checking'):
    for d in sorted(glob.glob(os.path.join(ta, man, '*', ''))):
        f = os.path.relpath(d, ta).replace(os.sep, '/')
        files = sorted(os.listdir(d))
        if files != ['01.md', 'sub-title.md', 'title.md']: hit('unusual file set', ' '.join(files), f)
        body = open(os.path.join(d, '01.md'), encoding='utf-8').read()
        for line in body.split('\n'):
            s = line.rstrip()
            m = re.match(r'(#+)\s', s)
            if m: hit(f'heading h{len(m.group(1))}', s, f)
            if re.match(r'\s*>', s): hit('blockquote' + (' nested' if re.match(r'\s*>\s*>', s) else ''), s, f)
            if re.match(r'\s*(\*|-|\+)\s', s): hit('bullet' + (' indented' if re.match(r'\s{2,}', s) else ''), s, f)
            if re.match(r'\s*\d+\.\s', s): hit('numbered' + (' indented' if re.match(r'\s{2,}', s) else ''), s, f)
            if re.match(r'\s*\|', s): hit('table row', s, f)
            if re.match(r'\s*(\*\s*){3,}$|\s*-{3,}$', s): hit('horizontal rule', s, f)
            if re.match(r'\s{4,}\S', s) and not re.match(r'\s*([*\-+>]|\d+\.)', s): hit('indented text', s, f)
        for k, rx in {'bold **': r'\*\*[^*]+\*\*', 'italic *x* / _x_': r'(?<![*\w])[*_][^*_\s][^*_]*[*_](?![*\w])',
                      'rc ta link': r'\[\[rc://[^/]*/ta/[^\]]+\]\]', 'rc tw link': r'\[\[rc://[^/]*/tw/[^\]]+\]\]',
                      'rc other link': r'\[\[rc://[^/]*/(?!ta/|tw/)[^\]]+\]\]', 'md link ../': r'\]\(\.\./[^)]*\)',
                      'md link http': r'\]\(https?://[^)]*\)', 'md link other': r'\]\((?!\.\./|https?://)[^)]*\)',
                      'bare url': r'(?<!\()https?://\S+', 'image': r'!\[', 'html tag': r'<(?!br)[a-zA-Z/][^>]*>',
                      '<br>': r'<br\s*/?>', 'footnote [^': r'\[\^', 'code `': r'`', 'brace {': r'\{',
                      'bible ref (Book c:v ULT)': r'\([1-3]?\s?[A-Z][a-z]+ \d+:\d+[^)]*\)'}.items():
            for m in re.finditer(rx, body): hit(k, body[max(0, m.start() - 20):m.end() + 20].replace('\n', '⏎'), f)
for k, n in sorted(feat.items(), key=lambda kv: -kv[1]):
    print(f'{n:6}  {k}')
    for e in ex[k]: print('          ' + e)

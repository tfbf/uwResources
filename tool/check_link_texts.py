"""Report links in the built tA/tW books whose text differs from the target article's title (review of A9)."""
import glob, os, re
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
S = os.path.join(ROOT, 'sources')
reg = {}
for line in open(os.path.join(ROOT, 'rules', 'article_chapters.tsv'), encoding='utf-8').read().split('\n')[1:]:
    c = line.split('\t')
    if len(c) == 6: reg[(c[0], c[2], c[3])] = c[1]
titles = {}
for p in glob.glob(os.path.join(S, 'unfoldingWord_en_ta@v92', '*', '*', 'title.md')):
    q = os.path.normpath(p).split(os.sep)
    titles[('ta', q[-3] + '/' + q[-2])] = open(p, encoding='utf-8').read().strip()
for p in glob.glob(os.path.join(S, 'unfoldingWord_en_tw@v92', 'bible', '*', '*.md')):
    q = os.path.normpath(p).split(os.sep)
    titles[('tw', q[-2] + '/' + q[-1][:-3])] = open(p, encoding='utf-8').readline().lstrip('#').strip()
for proj, coll in (('en_utw', 'tw'), ('en_uta', 'ta')):
    for f in sorted(glob.glob(os.path.join(ROOT, 'build', 'en', proj, '*.SFM'))):
        t = open(f, encoding='utf-8').read()
        n = diff = 0; ex = []
        for text, href in re.findall(r'jmp ([^|\\]*)\|link-href="([^"]*)"', t):
            m = re.fullmatch(r'(?:prj:en_ut([aw]) )?(XX[ABC]) (\d+):1', href)
            c = ('t' + m.group(1)) if m.group(1) else coll
            title = titles.get((c, reg.get((c, m.group(2), m.group(3)))))
            n += 1
            if title and text != title:
                diff += 1
                if len(ex) < 8: ex.append(f'{text!r} -> {title!r}')
        print(f'{os.path.basename(f)}: {n} links, {diff} with text other than the title')
        for e in ex: print('     ', e)

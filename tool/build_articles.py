"""Build translationAcademy (en_uta) or translationWords (en_utw) as Paratext extra books.

  python -I -X utf8 tool/build_articles.py ta            # build + validate -> build/en/en_uta/, reports/en/<tag>/ta_report.md
  python -I -X utf8 tool/build_articles.py tw            # build + validate -> build/en/en_utw/, reports/en/<tag>/tw_report.md
  python -I -X utf8 tool/build_articles.py ta install    # copy a PASSED build into the project (Paratext closed)

Both builds load tA and tW, so links between them resolve, and share the chapter registry
rules/article_chapters.tsv, which is written only when the build passes."""
import collections, hashlib, json, os, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context
from utnbuild import articles, articles_validate, typography
from utnbuild.install import install_files

FILE_NUM = {'XXA': 94, 'XXB': 95, 'XXC': 96}          # Paratext file numbers for XXA-XXC (book numbers 93-95)

def ta_tocs(ctx, cfg, ta_arts, registry, links):
    """tA: toc.yaml per manual; articles missing from the toc listed at the end"""
    tocs = collections.defaultdict(list)
    for man in ('translate', 'checking', 'intro', 'process'):
        book = cfg['ta']['books'][man]
        entries = articles.toc_order(os.path.join(ctx.S('ta'), man, 'toc.yaml'))
        if book == 'XXC': tocs[book].append((1, {'intro': 'Introduction', 'process': 'Process Manual'}[man], None))
        shift = 1 if book == 'XXC' else 0
        keys_in_toc = set()
        for depth, title, slug in entries:
            key = links.canon('ta', f'{man}/{slug}')[1] if slug else None
            if key and ('ta', key) not in registry: key = None          # toc link without article: listed, no link
            if key: keys_in_toc.add(key)
            tocs[book].append((depth + shift, title, key))
        missing = [a for a in ta_arts if a.group == man and a.key not in keys_in_toc]
        if missing:
            tocs[book].append((1 + shift, 'Other articles', None))
            tocs[book] += [(2 + shift, a.title, a.key) for a in missing]
    return tocs

def tw_tocs(cfg, tw_arts):
    """tW: alphabetical by title, grouped by first letter"""
    tocs = collections.defaultdict(list)
    for cat, book in cfg['tw']['books'].items():
        arts = sorted((a for a in tw_arts if a.group == cat), key=lambda a: (a.title.lower(), a.slug))
        letter = None
        for a in arts:
            first = a.title[:1].upper()
            if first != letter:
                letter = first; tocs[book].append((1, letter, None))
            tocs[book].append((2, a.title, a.key))
    return tocs

def load_articles(ctx):
    """tA and tW articles with the documented upstream corrections applied (also used by build_dicts.py).
    Returns (upstream rules, ta_arts, tw_arts, ta_problems, tw_problems, fix_failures)."""
    with open(os.path.join(ROOT, 'rules', 'ta_upstream.toml'), 'rb') as f: upstream = tomllib.load(f)
    ta_alias = {k.split(':', 1)[1]: v.split(':', 1)[1] for k, v in upstream.get('aliases', {}).items() if k.startswith('ta:')}
    ta_arts, ta_probs = articles.load_ta(ctx.S('ta'), ta_alias)
    tw_arts, tw_probs = articles.load_tw(ctx.S('tw'))
    # documented upstream text corrections (rules/ta_upstream.toml [replace]); an unmatched correction fails
    fix_fail = []
    by_key = {f'{a.coll}:{a.key}': a for a in ta_arts + tw_arts}
    for fx in upstream.get('replace', {}).get('fixes', []):
        a = by_key.get(fx['key'])
        if not a or fx['old'] not in a.body:
            fix_fail.append(f'UPSTREAM-FIX {fx["key"]}: text to correct not found (stale rule?)'); continue
        a.body = a.body.replace(fx['old'], fx['new'])
        (ta_probs if a.coll == 'ta' else tw_probs).append(f'UPSTREAM {fx["key"]}: text corrected ({fx["reason"]})')
    return upstream, ta_arts, tw_arts, ta_probs, tw_probs, fix_fail

def main(argv):
    if not argv or argv[0] not in ('ta', 'tw'):
        print(__doc__); return 2
    coll = argv[0]
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    ctx = Context(cfg, ROOT)
    ccfg = cfg[coll]
    tag = ctx.lock[coll]['tag']
    out_dir = os.path.join(ROOT, 'build', 'en', ccfg['project'])
    if argv[1:2] == ['install']:
        state = json.load(open(os.path.join(out_dir, 'build_state.json'), encoding='utf-8'))
        return 0 if install_files(ROOT, ccfg['paratext'], out_dir, state) else 1

    upstream, ta_arts, tw_arts, ta_probs, tw_probs, fix_fail = load_articles(ctx)
    reg_path = os.path.join(ROOT, 'rules', 'article_chapters.tsv')
    registry = articles.load_registry(reg_path)
    new_ta, ret_ta, p1 = articles.assign_chapters(ta_arts, cfg['ta']['books'], registry, 'ta', ctx.lock['ta']['tag'])
    new_tw, ret_tw, p2 = articles.assign_chapters(tw_arts, cfg['tw']['books'], registry, 'tw', ctx.lock['tw']['tag'])
    links = articles.Links(registry, cfg, {(a.coll, a.key): a.title for a in ta_arts + tw_arts}, upstream)

    arts = ta_arts if coll == 'ta' else tw_arts
    tocs = ta_tocs(ctx, cfg, ta_arts, registry, links) if coll == 'ta' else tw_tocs(cfg, tw_arts)
    rules = typography.load(ROOT)
    e = ctx.lock[coll]
    lock_line = f'{e["repo"]}@{e["tag"]} ({e["commit"][:10]})'
    books, p3 = articles.render_books(arts, registry, links, ccfg, coll, tag, lock_line, tocs, rules)
    books2, _ = articles.render_books(arts, registry, links, ccfg, coll, tag, lock_line, tocs, rules)

    project_of = {'ta': cfg['ta']['project'], 'tw': cfg['tw']['project']}
    def link_text_for(a):
        conv = articles.Converter(links, a.coll, a.group, a.slug, [])
        def f(text, target):
            r = conv._resolve_target(target)
            return articles.link_display(links, r, text) if r else text
        return f
    fail, warn = articles_validate.validate(books, arts, registry, coll, ctx.known, project_of, ctx.titles.rc,
                                            link_text_for)
    upstream_issues = sorted(set(p for p in p3 if p.startswith('UPSTREAM ')))
    fail = fix_fail + p1 + p2 + [p for p in p3 if not p.startswith('UPSTREAM ')] + fail
    if books != books2: fail.append('Q10: two builds differ')
    warn += (ta_probs if coll == 'ta' else tw_probs) + upstream_issues

    os.makedirs(out_dir, exist_ok=True)
    files = {}
    for book, text in books.items():
        fn = f'{FILE_NUM[book]}{book}{ccfg["file_suffix"]}'
        with open(os.path.join(out_dir, fn), 'wb') as f: f.write(text.replace('\n', '\r\n').encode('utf-8'))
        files[fn] = dict(book=book, sha=hashlib.sha256(text.encode('utf-8')).hexdigest())
    with open(os.path.join(ROOT, 'paratext', 'custom.sty'), encoding='utf-8') as f: sty = f.read()
    with open(os.path.join(out_dir, 'custom.sty'), 'wb') as f: f.write(sty.replace('\n', '\r\n').encode('utf-8'))
    passed = not fail
    json.dump(dict(passed=passed, files=files), open(os.path.join(out_dir, 'build_state.json'), 'w', encoding='utf-8'), indent=1)
    if passed: articles.save_registry(reg_path, registry)

    rep_dir = os.path.join(ROOT, 'reports', 'en', ctx.lock['tn']['tag']); os.makedirs(rep_dir, exist_ok=True)
    rep_p = os.path.join(rep_dir, f'{coll}_report.md')
    count = lambda b: sum(1 for r in registry.values() if r['collection'] == coll and r['book'] == b)
    with open(rep_p, 'w', encoding='utf-8') as f:
        f.write(f'# {ccfg["project"]} build ({e["repo"]} {tag})\n\nResult: **{"PASSED" if passed else "FAILED"}**\n\n')
        for b in sorted(books): f.write(f'- {b} {ccfg["book_titles"][b]}: {count(b)} chapters\n')
        f.write(f'- new chapters this build: tA {len(new_ta)}, tW {len(new_tw)}; retired: tA {len(ret_ta)}, tW {len(ret_tw)}\n')
        f.write('\n## Failures\n\n' + ('\n'.join('- ' + x for x in fail) or 'none'))
        f.write('\n\n## Warnings (upstream issues)\n\n' + ('\n'.join('- ' + x for x in warn) or 'none') + '\n')
    for b in sorted(books): print(f'{b}: {count(b)} chapters')
    print(f'new: tA {len(new_ta)}, tW {len(new_tw)} · retired: tA {len(ret_ta)}, tW {len(ret_tw)} · registry',
          'saved' if passed else 'NOT saved')
    print(f'{len(fail)} failures, {len(warn)} warnings -> {rep_p}')
    for x in fail[:25]: print('  FAIL', x[:230])
    return 0 if passed else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

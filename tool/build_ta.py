"""Build translationAcademy (and the chapter registry for tA + tW) as Paratext extra books for en_uta.

  python -I -X utf8 tool/build_ta.py            # build + validate -> build/en/en_uta/, reports/en/<tag>/ta_report.md
  python -I -X utf8 tool/build_ta.py install    # copy a PASSED build into en_uta (Paratext must be closed)

The chapter registry rules/article_chapters.tsv is written only when the build passes."""
import collections, json, os, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context
from utnbuild import articles, articles_validate, typography
from utnbuild.install import install_files

def main(argv):
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    ctx = Context(cfg, ROOT)
    tag = ctx.lock['ta']['tag']
    out_dir = os.path.join(ROOT, 'build', 'en', cfg['ta']['project'])
    if argv[:1] == ['install']:
        rep = json.load(open(os.path.join(out_dir, 'build_state.json'), encoding='utf-8'))
        return 0 if install_files(ROOT, cfg['ta']['paratext'], out_dir, rep) else 1

    with open(os.path.join(ROOT, 'rules', 'ta_upstream.toml'), 'rb') as f: upstream = tomllib.load(f)
    ta_alias = {k.split(':', 1)[1]: v.split(':', 1)[1] for k, v in upstream.get('aliases', {}).items() if k.startswith('ta:')}
    ta_arts, ta_probs = articles.load_ta(ctx.S('ta'), ta_alias)
    tw_arts, _ = articles.load_tw(ctx.S('tw'))
    reg_path = os.path.join(ROOT, 'rules', 'article_chapters.tsv')
    registry = articles.load_registry(reg_path)
    new_ta, ret_ta, p1 = articles.assign_chapters(ta_arts, cfg['ta']['books'], registry, 'ta', tag)
    new_tw, ret_tw, p2 = articles.assign_chapters(tw_arts, cfg['tw']['books'], registry, 'tw', ctx.lock['tw']['tag'])
    titles_of = {(a.coll, a.key): a.title for a in ta_arts + tw_arts}
    with open(os.path.join(ROOT, 'rules', 'ta_upstream.toml'), 'rb') as f: upstream = tomllib.load(f)
    links = articles.Links(registry, cfg, titles_of, upstream)

    # tables of contents: tA toc.yaml per manual, articles missing from the toc listed at the end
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

    rules = typography.load(ROOT)
    lock_line = ', '.join(f'{e["repo"]}@{e["tag"]} ({e["commit"][:10]})' for k, e in ctx.lock.items() if k == 'ta')
    books, p3 = articles.render_books(ta_arts, registry, links, cfg['ta'], 'ta', tag, lock_line, tocs, rules)
    books2, _ = articles.render_books(ta_arts, registry, links, cfg['ta'], 'ta', tag, lock_line, tocs, rules)

    project_of = {'ta': cfg['ta']['project'], 'tw': cfg['tw']['project']}
    fail, warn = articles_validate.validate(books, ta_arts, registry, 'ta', ctx.known, project_of, ctx.titles.rc)
    upstream_issues = sorted(set(p for p in p3 if p.startswith('UPSTREAM ')))
    fail = p1 + p2 + [p for p in p3 if not p.startswith('UPSTREAM ')] + fail
    if books != books2: fail.append('Q10: two builds differ')
    warn += ta_probs + upstream_issues

    os.makedirs(out_dir, exist_ok=True)
    files = {}
    for book, text in books.items():
        num = {'XXA': 94, 'XXB': 95, 'XXC': 96}[book]                    # Paratext file numbers for XXA-XXC
        fn = f'{num}{book}{cfg["ta"]["file_suffix"]}'
        with open(os.path.join(out_dir, fn), 'wb') as f: f.write(text.replace('\n', '\r\n').encode('utf-8'))
        files[fn] = dict(book=book, sha=__import__('hashlib').sha256(text.encode('utf-8')).hexdigest())
    with open(os.path.join(ROOT, 'paratext', 'custom.sty'), encoding='utf-8') as f: sty = f.read()
    with open(os.path.join(out_dir, 'custom.sty'), 'wb') as f: f.write(sty.replace('\n', '\r\n').encode('utf-8'))
    passed = not fail
    json.dump(dict(passed=passed, files=files), open(os.path.join(out_dir, 'build_state.json'), 'w', encoding='utf-8'), indent=1)
    if passed: articles.save_registry(reg_path, registry)

    rep_dir = os.path.join(ROOT, 'reports', 'en', ctx.lock['tn']['tag']); os.makedirs(rep_dir, exist_ok=True)
    with open(os.path.join(rep_dir, 'ta_report.md'), 'w', encoding='utf-8') as f:
        f.write(f'# en_uta build (en_ta {tag})\n\nResult: **{"PASSED" if passed else "FAILED"}**\n\n')
        for b in sorted(books):
            n = sum(1 for r in registry.values() if r['collection'] == 'ta' and r['book'] == b)
            f.write(f'- {b} {cfg["ta"]["book_titles"][b]}: {n} chapters\n')
        f.write(f'- new chapters this build: tA {len(new_ta)}, tW {len(new_tw)}; retired: tA {len(ret_ta)}, tW {len(ret_tw)}\n')
        f.write('\n## Failures\n\n' + ('\n'.join('- ' + x for x in fail) or 'none'))
        f.write('\n\n## Warnings (upstream tA issues)\n\n' + ('\n'.join('- ' + x for x in warn) or 'none') + '\n')
    for b in sorted(books):
        print(f'{b}: {sum(1 for r in registry.values() if r["collection"] == "ta" and r["book"] == b)} chapters')
    print(f'new: tA {len(new_ta)}, tW {len(new_tw)} · retired: tA {len(ret_ta)}, tW {len(ret_tw)} · registry',
          'saved' if passed else 'NOT saved')
    print(f'{len(fail)} failures, {len(warn)} warnings -> {os.path.join(rep_dir, "ta_report.md")}')
    for x in fail[:25]: print('  FAIL', x[:230])
    return 0 if passed else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

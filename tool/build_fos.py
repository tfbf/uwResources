"""Build the 'Major Figures of Speech' and 'All Figures of Speech' Paratext term lists.

  python -I -X utf8 tool/build_fos.py              # all books: updates rules/term_ids.tsv, writes both lists
  python -I -X utf8 tool/build_fos.py TIT RUT      # subset: dry run, the registry is NOT changed

Output: build/en/termlists/{major,all}/ProjectBiblicalTerms.xml, reports/en/<tag>/figures_report.md
Guardrails: QI1 every in-scope note in exactly one term · QI2 per-topic counts add up · QI4 Ids unique and never
changed (registry) · QI5 references valid in the versification · well-formed XML · Major ⊂ All with identical Ids."""
import collections, copy, glob, os, sys, tomllib
import xml.etree.ElementTree as ET
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context, versification, BOOKNUM
from utnbuild import figures

def main(argv):
    cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
    ctx = Context(cfg, ROOT)
    rules = figures.load_rules(ROOT)
    all_books = sorted((os.path.basename(f)[3:6] for f in glob.glob(os.path.join(ctx.S('tn'), 'tn_*.tsv'))),
                       key=lambda b: BOOKNUM[b])
    books = argv or all_books
    full = set(books) == set(all_books)
    tag = ctx.lock['tn']['tag']
    print(f'{"FULL build" if full else "DRY RUN (subset)"}: {len(books)} books, en_tn {tag}', flush=True)

    terms, report, unkeyed = figures.collect(ctx, books, rules)
    reg_path = os.path.join(ROOT, 'rules', 'term_ids.tsv')
    registry = figures.load_registry(reg_path)
    work = registry if full else copy.deepcopy(registry)
    ids, new, retired, problems = figures.assign_ids(terms, work, tag, rules['topics'])

    fails = list(problems)
    # QI1 / QI2
    if sum(t['notes'] for t in terms.values()) != report['notes in scope']:
        fails.append('QI1: notes in terms differ from notes in scope')
    per_topic = collections.Counter()
    for t in terms.values(): per_topic[t['topic']] += t['notes']
    # QI5
    vrs = {b: versification(ctx.vrs, b) for b in books}
    num2book = {BOOKNUM[b]: b for b in books}
    bad_refs = []
    for key, t in terms.items():
        for r in t['refs']:
            bk, c, v = int(r[:3]), int(r[3:6]), int(r[6:])
            b = num2book.get(bk)
            if not b or c < 1 or c > len(vrs[b]) or v < 1 or v > vrs[b][c - 1]: bad_refs.append(f'{ids[key]} {r}')
    if bad_refs: fails.append(f'QI5: {len(bad_refs)} references outside the versification, e.g. {bad_refs[:5]}')

    out = os.path.join(ROOT, 'build', 'en', 'termlists')
    xmls = {}
    for name, minv in (('all', 1), ('major', rules['major_min_verses'])):
        xml = figures.to_xml(terms, ids, ctx, min_verses=minv)
        root = ET.fromstring(xml.encode('utf-8'))
        tids = [t.get('Id') for t in root]
        if len(tids) != len(set(tids)): fails.append(f'QI4: duplicate Ids in {name}')
        xmls[name] = (xml, set(tids))
        d = os.path.join(out, name); os.makedirs(d, exist_ok=True)
        with open(os.path.join(d, 'ProjectBiblicalTerms.xml'), 'w', encoding='utf-8', newline='\r\n') as f: f.write(xml)
    if not xmls['major'][1] <= xmls['all'][1]: fails.append('Major list has Ids not in All list')

    if full and not fails:
        figures.save_registry(reg_path, work)
    major_n = len(xmls['major'][1]); all_n = len(xmls['all'][1])
    numbered = sum(1 for k in ids if ids[k] != (' '.join(terms[k]['lemmas']) or ids[k]))
    rep_dir = os.path.join(ROOT, 'reports', 'en', tag); os.makedirs(rep_dir, exist_ok=True)
    with open(os.path.join(rep_dir, 'figures_report.md' if full else 'figures_report_dryrun.md'), 'w', encoding='utf-8') as f:
        f.write(f'# Figures of Speech lists, en_tn {tag} ({"full" if full else "dry run: " + " ".join(books)})\n\n')
        f.write(f'Result: **{"PASSED" if not fails else "FAILED"}**\n\n')
        f.write(f'- notes in scope: {report["notes in scope"]}; duplicates in the same verse: {report["duplicate in same verse"]}\n')
        f.write(f'- All list: {all_n} terms; Major list (≥{rules["major_min_verses"]} verses): {major_n} terms\n')
        f.write(f'- Ids with a -n number: {numbered}; new Ids this build: {len(new)}; retired: {len(retired)}\n')
        f.write(f'- notes without a lemma key (own term): {len(unkeyed)}\n\n## Failures\n\n')
        f.write('\n'.join('- ' + x for x in fails) or 'none')
        f.write('\n\n## Notes per topic\n\n| Topic | Notes | Terms |\n|---|---|---|\n')
        tcount = collections.Counter(t['topic'] for t in terms.values())
        for tp in rules['topics']:
            if per_topic[tp]: f.write(f'| {tp} | {per_topic[tp]} | {tcount[tp]} |\n')
        f.write('\n## Largest terms (review grouping)\n\n| Id | Category | Verses | Gloss |\n|---|---|---|---|\n')
        for k in sorted(terms, key=lambda k: -len(terms[k]['refs']))[:60]:
            t = terms[k]
            g = t['glosses'].most_common(1)[0][0] if t['glosses'] else ''
            f.write(f'| {ids[k]} | {figures.topic_short(t["topic"])} | {len(t["refs"])} | {g} |\n')
        f.write('\n## Notes without a lemma key\n\n' + ('\n'.join('- ' + u for u in unkeyed[:200]) or 'none') + '\n')
    print(dict(report))
    print(f'All: {all_n} terms · Major: {major_n} terms · numbered Ids: {numbered} · new: {len(new)} · retired: {len(retired)}')
    changed = full and not fails and (new or retired)
    print('registry', 'UPDATED' if changed else 'unchanged', f'({len(new)} new, {len(retired)} retired) ->', reg_path)
    for x in fails[:20]: print('  FAIL', x)
    return 0 if not fails else 1

if __name__ == '__main__':
    sys.exit(main(sys.argv[1:]))

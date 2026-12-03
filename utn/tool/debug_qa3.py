"""Show the QA3 comparison for one article: python -I -X utf8 tool/debug_qa3.py translate/figs-doublenegatives"""
import os, re, sys, tomllib
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context
from utnbuild import articles, articles_validate as av
cfg = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb')); ctx = Context(cfg, ROOT)
key = sys.argv[1]
arts, _ = articles.load_ta(ctx.S('ta'))
a = next(x for x in arts if x.key == key)
reg = articles.load_registry(os.path.join(ROOT, 'rules', 'article_chapters.tsv'))
articles.assign_chapters(arts, cfg['ta']['books'], reg, 'ta', 'v')
tw, _ = articles.load_tw(ctx.S('tw')); articles.assign_chapters(tw, cfg['tw']['books'], reg, 'tw', 'v')
links = articles.Links(reg, cfg, {(x.coll, x.key): x.title for x in arts + tw})
lines = articles.Converter(links, 'ta', a.group, a.slug, []).blocks(a.body)
u, s = av._plain_usfm(lines), av._plain_md(a.body, ctx.titles.rc)
j = next((i for i in range(min(len(u), len(s))) if u[i] != s[i]), min(len(u), len(s)))
print(len(u), len(s)); print("USFM tail:", repr(u[j-60:j+200])); print("MD tail  :", repr(s[j-60:j+200]))

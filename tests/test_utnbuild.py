"""Regression and guardrail tests.   Run:  python -I -X utf8 -m unittest discover -s tests -v   (from utn/)

1. Golden quotes      : hand-checked GL phrases / interlinear cells (Q8)
2. Golden translit    : hand-checked transliterations (Q15)
3. Mutation tests     : damage a valid build in a specific way; the matching guardrail must fail
4. Unsupported shapes : must be reported, never silently dropped
"""
import os, re, sys, tomllib, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild.pipeline import Context
from utnbuild.quotes import resolve
from utnbuild.render import render_book
from utnbuild.validate import validate_book
from utnbuild.translit import translit
from utnbuild.notes import read_tsv

CFG = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
CTX = Context(CFG, ROOT)
_cache = {}

def book(b):
    if b not in _cache: _cache[b] = CTX.book(b)
    return _cache[b]

def res(b, nid):
    notes, _, src, _ = book(b)
    n = next(x for x in notes if x.id == nid)
    return resolve(n.quote, n.occ, n.verses, src['orig'], src['ult'], src['ust'], n.chapter,
                   src['ult_bridges'], src['ust_bridges'])

class GoldenQuotes(unittest.TestCase):
    def check(self, b, nid, gl, cells=None):
        r = res(b, nid)
        self.assertTrue(r.ok, r.issues)
        self.assertEqual(r.gl_phrase, gl)
        if cells:
            self.assertEqual([(c.orig, r.ult.text(c.ult)) for c in r.cells], cells)
        return r

    def test_second_occurrence_of_word_inside_verse(self):          # Θεοῦ is the 2nd in TIT 1:1
        self.check('TIT', 'xrtm', 'of the chosen people of God',
                   [('ἐκλεκτῶν', 'of the chosen people'), ('Θεοῦ', 'of God')])

    def test_long_quote(self):
        self.check('TIT', 'rtc9', 'for the faith of the chosen people of God and knowledge of the truth')

    def test_hyphenated_english(self):
        self.check('TIT', 'vyuu', 'the non-lying God')

    def test_split_english_alignment_shows_gap(self):
        r = self.check('TIT', 'xyz9', 'with the certain hope of eternal life')
        self.assertIn(('ζωῆς', 'of … life'), [(c.orig, r.ult.text(c.ult)) for c in r.cells])

    def test_discontinuous_quote(self):
        self.check('TIT', 'swi9', 'he revealed his word')
        self.check('TIT', 'wd6q', 'faithful children')

    def test_occurrence_2(self):
        # ROM 1:17 "ἐκ πίστεως εἰς πίστιν … ἐκ πίστεως ζήσεται": the 2nd πίστεως is "live by faith" (the 3rd
        # English "faith"; the middle one translates πίστιν, a different form)
        r = self.check('ROM', 'e7eu', 'faith')
        last_faith = len(r.ult.eng) - 1 - r.ult.eng[::-1].index('faith')
        self.assertEqual(r.cells[0].ult, [last_faith])

    def test_hebrew_with_word_joiner(self):
        self.check('RUT', 'm9nl', 'in the days of the ruling of the judges',
                   [('בִּימֵי֙', 'in the days of'), ('שְׁפֹ֣ט', 'the ruling of'), ('הַשֹּׁפְטִ֔ים', 'the judges')])

    def test_verse_range_and_ust_bridge(self):                         # 3JN 1:6-7, UST bridges v6-7
        r = self.check('3JN', 'jfun', 'whom you will do well to send on worthily of God, for they went out '
                                      'for the sake of the name, receiving nothing from the Gentiles')
        verse7 = [c for c in r.cells if c.orig == 'ἐξῆλθον'][0]
        self.assertNotEqual(r.ust.text(verse7.ust), '—')

    # --- found by the differential test against unfoldingWord's tsv-quote-converters (Q8) ---
    def test_supplied_words_keep_braces_and_punctuation(self):
        self.check('TIT', 'y3zb', 'Cretans {are} always liars')
        self.check('TIT', 'abc1', 'sound in faith, in love, {and} in perseverance')

    def test_phrase_starting_and_ending_inside_braces(self):        # ULT text is literally "God{, is there}?"
        self.check('ROM', 'ya6m', '{There is} no unrighteousness with God{, is there}')

    def test_segment_starting_inside_brace_span(self):              # ULT "what {is their} acceptance"
        self.check('ROM', 'ui3i', 'their … {their} acceptance')

    def test_punctuation_across_verses_in_range(self):              # 3JN 1:6 ends with a comma
        r = res('3JN', 'jfun')
        self.assertIn('worthily of God, for they went out', r.gl_phrase)

    def test_passage_note_without_quote(self):                      # ROM 3:1-9, Occurrence 0
        r = res('ROM', 'v788')
        self.assertTrue(r.ok and r.general)

class GoldenTranslit(unittest.TestCase):
    GREEK = {'κατὰ': 'kata', 'ἐκλεκτῶν': 'eklektōn', 'Θεοῦ': 'Theou', 'ὁ': 'ho', 'ἀψευδὴς': 'apseudēs',
             'αἰωνίων': 'aiōniōn', 'ἐπ’': 'ep’', 'αὐτοῦ': 'autou', 'ἁγίῳ': 'hagiǭ', 'ῥῆμα': 'rhēma',
             'υἱὸς': 'hyios', 'Χριστοῦ': 'Christou', 'ἄγγελος': 'angelos', 'ψυχή': 'psychē', 'ἔλεγχος': 'elenchos'}
    HEBREW = {'וַיְהִי': 'vayehi', 'שְׁפֹט': 'shefot', 'הַשֹּׁפְטִים': 'hashshofetim', 'בָּאָרֶץ': 'baarets',
              'אִישׁ': 'ish', 'אֶפְרָתִים': 'efratim', 'רוּחַ': 'ruakh', 'יְהוּדָה': 'yehuda', 'לֶחֶם': 'lekhem',
              'נָעֳמִי': 'naomi', 'וַיֵּלֶךְ': 'vayyelekh', 'יִשְׂרָאֵל': 'yisrael', 'מִשְׁפָּט': 'mishpat',
              'שְׁמוּאֵל': 'shemuel', 'דָּבָר': 'davar', 'מַשָּׂא': 'massa'}
    def test_greek(self):
        for w, t in self.GREEK.items(): self.assertEqual(translit(w, 'grc'), t, w)
    def test_hebrew(self):
        for w, t in self.HEBREW.items(): self.assertEqual(translit(w, 'hbo'), t, w)

class ApostropheRules(unittest.TestCase):
    """every example in rules/apostrophes.toml must hold, for each rule on its own and for the whole file"""
    def test_rule_examples(self):
        from utnbuild.typography import Rules
        import copy
        for r in CTX.rules.rules:
            single = copy.copy(CTX.rules); single.rules = [r]; single.exceptions = []
            for inp, exp in r['examples']:
                self.assertEqual(single.apply(inp)[0], exp, f'{r["id"]}: {inp!r}')

    def test_built_text_has_no_medial_closing_quote(self):
        notes, _, src, vch = book('TIT')
        usfm, _ = render_book('TIT', notes, src, CTX.titles, CFG, vch, CTX.lock, CTX.rules)
        self.assertNotRegex(usfm, r'(?<=[^\W\d_])’(?=[^\W\d_])')
        self.assertIn('Godʼs', usfm)
        self.assertIn('\\zol κατʼ\\zol*', usfm)

class TermIdRegistry(unittest.TestCase):
    """rules/term_ids.tsv semantics: an Id, once given, never changes and is never reused"""
    @staticmethod
    def term(lemmas):
        return dict(lemmas=lemmas, refs={'001001001'}, notes=1)

    def assign(self, terms, reg):
        from utnbuild import figures
        order = ['figs-metonymy', 'figs-metaphor', 'figs-idiom']
        return figures.assign_ids(terms, reg, 'vT', order)

    def test_unique_word_gets_bare_id_shared_word_gets_numbers_in_topic_order(self):
        reg = {}
        ids, new, _, probs = self.assign({('figs-metaphor', 'H1004'): self.term(['בַּיִת']),
                                          ('figs-metonymy', 'H1004'): self.term(['בַּיִת']),
                                          ('figs-idiom', 'H1323'): self.term(['בַּת'])}, reg)
        self.assertEqual(probs, [])
        self.assertEqual(ids[('figs-metonymy', 'H1004')], 'בַּיִת-1')   # metonymy comes first in topic order
        self.assertEqual(ids[('figs-metaphor', 'H1004')], 'בַּיִת-2')
        self.assertEqual(ids[('figs-idiom', 'H1323')], 'בַּת')

    def test_existing_ids_never_change_when_a_new_figure_arrives(self):
        reg = {}
        self.assign({('figs-idiom', 'H1323'): self.term(['בַּת'])}, reg)                   # release 1: bare
        ids, new, _, probs = self.assign({('figs-idiom', 'H1323'): self.term(['בַּת']),
                                          ('figs-metaphor', 'H1323'): self.term(['בַּת'])}, reg)   # release 2
        self.assertEqual(probs, [])
        self.assertEqual(ids[('figs-idiom', 'H1323')], 'בַּת')        # unchanged
        self.assertEqual(ids[('figs-metaphor', 'H1323')], 'בַּת-2')   # bare counts as 1

    def test_removed_figure_is_retired_and_gets_its_id_back(self):
        reg = {}
        self.assign({('figs-metonymy', 'H1004'): self.term(['בַּיִת']),
                     ('figs-metaphor', 'H1004'): self.term(['בַּיִת'])}, reg)
        _, _, retired, _ = self.assign({('figs-metonymy', 'H1004'): self.term(['בַּיִת'])}, reg)
        self.assertEqual([r['id'] for r in retired], ['בַּיִת-2'])
        ids, new, _, _ = self.assign({('figs-metonymy', 'H1004'): self.term(['בַּיִת']),
                                      ('figs-idiom', 'H1004'): self.term(['בַּיִת']),
                                      ('figs-metaphor', 'H1004'): self.term(['בַּיִת'])}, reg)
        self.assertEqual(ids[('figs-metaphor', 'H1004')], 'בַּיִת-2')  # same Id as before
        self.assertEqual(ids[('figs-idiom', 'H1004')], 'בַּיִת-3')     # -2 is never reused

    def test_tampered_registry_is_caught(self):
        reg = {}
        self.assign({('figs-idiom', 'H1323'): self.term(['בַּת']), ('figs-idiom', 'H1324'): self.term(['בַּת'])}, reg)
        reg[('figs-idiom', 'H1324')]['id'] = 'בַּת-1'                  # two figures with one Id
        _, _, _, probs = self.assign({('figs-idiom', 'H1323'): self.term(['בַּת'])}, reg)
        self.assertTrue(any('used twice' in p for p in probs))

class Articles(unittest.TestCase):
    """tA/tW article conversion, chapter registry and its guardrails"""
    @staticmethod
    def conv():
        from utnbuild import articles
        reg = {('ta', 'translate/figs-metaphor'): dict(collection='ta', key='translate/figs-metaphor', book='XXA',
                                                       chapter='7', assigned_in='v', status='active')}
        links = articles.Links(reg, CFG, {('ta', 'translate/figs-metaphor'): 'Metaphor'})
        return articles.Converter(links, 'ta', 'translate', 'x', [])

    def test_literal_backslash_never_becomes_a_marker(self):
        out = self.conv().inline('each chapter is marked like this ‘‘\\c 1’’')
        self.assertNotIn('\\c 1', out); self.assertIn('＼c 1', out)

    def test_bold_around_link_nests_correctly(self):
        out = self.conv().inline('**[Metaphor](../figs-metaphor/01.md)** — text')
        self.assertEqual(out, '\\zbd \\+jmp Metaphor|link-href="XXA 7:1"\\+jmp*\\zbd* — text')

    def test_flattened_table_is_rebuilt(self):
        lines = self.conv().blocks('| a | b | | --- | --- | | four | fourth | | ten | tenth |\n')
        self.assertEqual(lines, ['\\tr \\th1 a \\th2 b', '\\tr \\tc1 four \\tc2 fourth', '\\tr \\tc1 ten \\tc2 tenth'])

    def test_chapter_registry_is_append_only(self):
        from utnbuild import articles
        A = lambda s: articles.Article('ta', 'translate', s, s, '', '')
        reg = {}
        articles.assign_chapters([A('a'), A('b'), A('c')], {'translate': 'XXA'}, reg, 'ta', 'v1')
        new, retired, probs = articles.assign_chapters([A('a'), A('new'), A('c')], {'translate': 'XXA'}, reg, 'ta', 'v2')
        ch = {k[1]: int(r['chapter']) for k, r in reg.items()}
        self.assertEqual((ch['translate/a'], ch['translate/b'], ch['translate/c'], ch['translate/new']), (1, 2, 3, 4))
        self.assertEqual([r['key'] for r in retired], ['translate/b'])
        self.assertEqual(probs, [])

    def _books(self):
        from utnbuild import articles
        arts = [articles.Article('ta', 'translate', 'one', 'One', 'What?', 'Body text with **bold**.'),
                articles.Article('ta', 'translate', 'two', 'Two', 'Why?', 'See [One](../one/01.md).')]
        reg = {}
        articles.assign_chapters(arts, {'translate': 'XXA'}, reg, 'ta', 'v')
        links = articles.Links(reg, CFG, {(a.coll, a.key): a.title for a in arts})
        books, probs = articles.render_books(arts, reg, links, {'title': 'T', 'book_titles': {'XXA': 'B'}}, 'ta', 'v', 'src', {})
        return arts, reg, books

    def validate_articles(self, books, arts, reg):
        from utnbuild import articles_validate
        return articles_validate.validate(books, arts, reg, 'ta', CTX.known, {'ta': 'en_uta', 'tw': 'en_utw'}, CTX.titles.rc)[0]

    def test_article_book_baseline_is_clean(self):
        arts, reg, books = self._books()
        self.assertEqual(self.validate_articles(books, arts, reg), [])

    def test_article_mutations_are_caught(self):
        arts, reg, books = self._books()
        b = books['XXA']
        cases = {'QA1': b.replace('\\zid ta:translate/two\\zid*', ''),                   # article lost
                 'QA2': b.replace('XXA 1:1', 'XXA 9:1'),                                   # link to a missing chapter
                 'QA3': b.replace('Body text', 'Body txt'),                                 # wording changed
                 'Q5': b.replace('Body text', 'Body \\c 3 text')}                           # USFM sample leaked as marker
        for code, text in cases.items():
            fails = self.validate_articles({'XXA': text}, arts, reg)
            self.assertTrue(any(f.startswith(code) for f in fails), f'{code} not raised: {fails[:3]}')

class Mutations(unittest.TestCase):
    """each mutation of a valid Titus build must be caught by the named guardrail"""
    @classmethod
    def setUpClass(cls):
        cls.notes, _, cls.src, cls.vch = book('TIT')
        cls.usfm, cls.info = render_book('TIT', cls.notes, cls.src, CTX.titles, CFG, cls.vch, CTX.lock, CTX.rules)
        cls.info.pop('_typography', None)

    def run_validate(self, text):
        return validate_book('TIT', text, self.notes, self.info, CTX.titles, CTX.known, self.vch)[0]

    def assertCaught(self, text, code):
        fails = self.run_validate(text)
        self.assertTrue(any(f.startswith(code) for f in fails), f'{code} not raised; got {fails[:3]}')

    def test_baseline_is_clean(self):
        self.assertEqual(self.run_validate(self.usfm), [])

    def test_missing_note(self):
        t = re.sub(r'\\zqh [^\n]*\\zid xrtm\\zid\*\n(?:(?!\\zqh|\\b|\\m\n)[^\n]*\n)*', '', self.usfm, count=1)
        self.assertCaught(t.replace('\\zid xrtm\\zid*', ''), 'Q2')

    def test_duplicate_note(self):
        line = next(l for l in self.usfm.split('\n') if '\\zid xrtm' in l)
        self.assertCaught(self.usfm.replace(line, line + '\n' + line, 1), 'Q2')

    def test_changed_word(self):
        self.assertCaught(self.usfm.replace('passive form', 'pasive form', 1), 'Q3')

    def test_dropped_alternate_translation(self):
        line = next(l for l in self.usfm.split('\n') if l.startswith('\\tr \\tc1 \\bd Alternate'))
        self.assertCaught(self.usfm.replace(line + '\n', '', 1), 'Q3')

    def test_note_under_wrong_verse(self):
        lines = self.usfm.split('\n')
        i = next(k for k, l in enumerate(lines) if '\\zid vyuu' in l)     # a 1:2 note
        j = next(k for k, l in enumerate(lines) if l.startswith('\\v 1 '))
        moved = lines[:j + 1] + [lines[i]] + lines[j + 1:i] + lines[i + 1:]
        self.assertCaught('\n'.join(moved), 'Q4')

    def test_unknown_marker(self):
        self.assertCaught(self.usfm.replace('\\zqh ', '\\zqx ', 1), 'Q5')

    def test_unbalanced_marker(self):
        self.assertCaught(self.usfm.replace('\\bd*', '', 3), 'Q5')

    def test_missing_verse(self):
        self.assertCaught(re.sub(r'\\v 5 [^\n]*\n', '', self.usfm, count=1), 'Q5')

    def test_too_many_table_cells(self):
        self.assertCaught(self.usfm.replace('\\tc2 \\zol', '\\tc13 \\zol', 1), 'Q5')

    def test_markdown_leftover(self):
        self.assertCaught(self.usfm.replace('passive form', '**passive** form', 1), 'Q6')

    def test_rc_link_leftover(self):
        self.assertCaught(self.usfm.replace('passive form', '[[rc://*/ta/man/translate/x]] form', 1), 'Q6')

    def test_invisible_character(self):
        self.assertCaught(self.usfm.replace('passive form', 'passive⁠ form', 1), 'Q7')

    def test_not_nfc(self):
        self.assertCaught(self.usfm.replace('Θεοῦ', 'Θεοῦ', 1), 'Q7')

    def test_medial_closing_quote(self):          # the Paratext "word medial" error must be caught
        self.assertCaught(self.usfm.replace('Godʼs', 'God’s', 1), 'Q7')

    def test_interlinear_row_missing(self):
        line = next(l for l in self.usfm.split('\n') if l.startswith('\\tr \\tc1 \\zlb UST'))
        self.assertCaught(self.usfm.replace(line + '\n', '', 1), 'Q16')

class Unsupported(unittest.TestCase):
    def test_psalm_title_notes_sit_before_verse_1_and_pass(self):        # tN "3:front" = the Psalm title
        notes, _, src, vch = book('PSA')
        sub = [n for n in notes if n.chapter == 3]
        usfm, info = render_book('PSA', sub, src, CTX.titles, CFG, vch, CTX.lock, CTX.rules)
        info.pop('_typography', None)
        fails = validate_book('PSA', usfm, sub, info, CTX.titles, CTX.known, vch)[0]
        front_ids = [n.id for n in sub if n.verse == 'front']
        self.assertTrue(front_ids)
        self.assertFalse([f for f in fails if any(i in f for i in front_ids)], fails[:5])
        ch3 = usfm[usfm.index('\\c 3\n'):]
        self.assertLess(ch3.index(f'\\zid {front_ids[0]}\\zid*'), ch3.index('\\v 1 '))
        self.assertTrue(info[front_ids[0]]['ok'])                           # resolved against the UHB title

    def test_verse_list_reference(self):                                    # "5:1,3,8,12" occurs in PSA
        import tempfile
        p = os.path.join(tempfile.mkdtemp(), 'tn_TST.tsv')
        open(p, 'w', encoding='utf-8').write('Reference\tID\tTags\tSupportReference\tQuote\tOccurrence\tNote\n'
                                             '1:1,3,5\tabcd\t\t\tx\t1\tnote\n')
        notes, problems = read_tsv(p, 'TST')
        self.assertEqual(problems, []); self.assertEqual((notes[0].verse, notes[0].verses), (1, [1, 3, 5]))

if __name__ == '__main__':
    unittest.main()

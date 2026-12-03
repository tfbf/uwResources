"""Tests for the XML dictionaries (en_uta_d, en_utw_d): keys, conversion and the QD checks (mutations)."""
import collections, os, sys, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
from utnbuild import articles, dictionary as D

B = chr(92)

def art(coll, group, slug, title, body):
    return articles.Article(coll, group, slug, title, '', body)

class Keys(unittest.TestCase):
    def test_auto_key(self):
        self.assertEqual(D.auto_key(art('tw', 'kt', 'worship', 'prostrate, bow down, worship', '')), 'worship')
        self.assertEqual(D.auto_key(art('tw', 'names', 'abraham', 'Abraham, Abram', '')), 'Abraham')
        self.assertEqual(D.auto_key(art('ta', 'translate', 'figs-metaphor', 'Metaphor', '')), 'Metaphor')

    def test_registry_is_permanent(self):
        reg = {}
        a1, a2 = art('tw', 'kt', 'faith', 'faith', ''), art('tw', 'kt', 'believe', 'believe, belief', '')
        new, ret, p = D.assign_keys([a1, a2], 'tw', reg, {}, 'v92')
        self.assertEqual((sorted(new), ret, p), (['believe', 'faith'], [], []))
        a1.title = 'faith, trust'                                     # a later title change never renames
        new, ret, p = D.assign_keys([a1], 'tw', reg, {}, 'v93')        # believe removed upstream -> retired
        self.assertEqual((new, ret), ([], ['believe']))
        self.assertEqual(reg[('tw', 'kt/faith')]['key'], 'faith')
        a3 = art('tw', 'other', 'believe2', 'believe', '')              # a retired key is never given out again
        new, ret, p = D.assign_keys([a1, a3], 'tw', reg, {}, 'v94')
        self.assertTrue(p and 'already used' in p[0], p)

    def test_comma_and_clash_rejected(self):
        reg = {}
        _, _, p = D.assign_keys([art('ta', 'translate', 'x', 'First, Second', '')], 'ta', reg, {}, 'v92')
        self.assertIn('comma', p[0])
        _, _, p = D.assign_keys([art('tw', 'other', 'court', 'court', ''), art('tw', 'other', 'court-legal', 'court', '')],
                                'tw', {}, {}, 'v92')
        self.assertIn('already used', p[0])

def build_one(body, coll='tw', verses=None):
    a = art(coll, 'kt', 'faith', 'faith', body)
    base = articles.Links({}, {}, {('tw', 'kt/faith'): 'faith'})
    links = D.DictLinks(base, {('tw', 'kt/faith')})
    verses = verses or D.Verses({'ACT': {(6, 7)}, 'LUK': {(13, 32)}}, {'DEU': ({(19, 1), (19, 2), (19, 4)}, {(19, 2): 3})},
                                {'Acts': 'ACT', 'Luke': 'LUK', 'Deuteronomy': 'DEU', 'Isaiah': 'ISA'})
    stats, problems = collections.Counter(), []
    def href_of(h):
        if h.startswith('dict:tw:'): return 'prj:en_utw_d,' + {'kt/faith': 'faith'}[h[8:]]
        return h[6:] if h.startswith('verse:') else None
    x, _ = D.entry_xml(a, 'faith', links, problems, verses, stats, None, href_of)
    xml = '<entries>' + x + '</entries>'
    index = '<entries><entry>faith</entry></entries>'
    check = lambda xx: D.validate(xx, index, [a], {'kt/faith': 'faith'}, 'tw', {'en_utw_d': {'faith'}}, verses,
                                  lambda rc: None, lambda _a: (lambda text, target: text))[0]
    return xml, stats, check

BODY = ('## Definition:\n\nThe term **faith** means trust.\n\n'
        '> Go and tell that fox (Luke 13:32a ULT)\n\n'
        '| A | B |\n| --- | --- |\n| 1 | 2 |\n\n'
        '* Deuteronomy 19:3 UST shows it.\n* See (Isaiah 64:8 ULT).\n\n'
        '## Bible References:\n\n* [Acts 6:7](rc://en/tn/help/act/06/7)\n* [5:6](rc://en/tn/help/obs/05/06)\n')

class Convert(unittest.TestCase):
    def test_elements_and_links(self):
        xml, stats, check = build_one(BODY)
        self.assertEqual(check(xml), [])
        self.assertIn('<strong>faith</strong>', xml)
        self.assertIn('<example><p level="1">Go and tell that fox (<ref href="LUK.13.32">Luke 13:32a ULT</ref>)</p></example>', xml)
        self.assertIn('<table><tr><th>A</th><th>B</th></tr><tr><td>1</td><td>2</td></tr></table>', xml)
        self.assertIn('<ref href="prj:en_ust,DEU.19.2">Deuteronomy 19:3 UST</ref>', xml)        # inside the UST bridge 2-3
        self.assertIn('<ref href="ACT.6.7">Acts 6:7</ref>', xml)
        self.assertIn('See (Isaiah 64:8 ULT)', xml)                                           # unreleased: plain
        self.assertEqual((stats['obs'], stats['no_target'], stats['ust_links']), (1, 1, 1))

    def test_unreleased_book_by_versification(self):
        v = D.Verses({'ACT': {(6, 7)}, 'LUK': {(13, 32)}}, {}, {'Acts': 'ACT', 'Luke': 'LUK', 'Isaiah': 'ISA'},
                     vrs={'ISA': {(64, 8)}})
        xml, stats, _ = build_one('See (Isaiah 64:8 ULT) and (Isaiah 64:99).\n', verses=v)
        self.assertIn('<ref href="ISA.64.8">Isaiah 64:8 ULT</ref>', xml)        # scrolls any Bible that has Isaiah
        self.assertIn('(Isaiah 64:99)', xml)                                    # not in versification: plain
        self.assertEqual(stats['no_target'], 1)

    def test_QD1_missing_entry(self):
        xml, _, check = build_one(BODY)
        self.assertTrue(any(f.startswith('QD1') for f in check('<entries></entries>')))

    def test_QD2_broken_link(self):
        xml, _, check = build_one(BODY)
        self.assertTrue(any(f.startswith('QD2') for f in check(xml.replace('ACT.6.7', 'ACT.6.99'))))
        self.assertTrue(any(f.startswith('QD2') for f in check(xml.replace('href="LUK.13.32"', 'href="prj:en_utw_d,nothing"'))))

    def test_QD3_wording(self):
        xml, _, check = build_one(BODY)
        self.assertTrue(any(f.startswith('QD3') for f in check(xml.replace('means trust', 'means belief'))))
        self.assertTrue(any(f.startswith('QD3') for f in check(xml.replace('<td>2</td>', '<td></td>'))))

    def test_QD4_leftover_and_wellformed(self):
        xml, _, check = build_one(BODY)
        self.assertTrue(any(f.startswith('QD4') for f in check(xml.replace('means trust', 'means **trust'))))
        self.assertTrue(any(f.startswith('QD4') for f in check(xml.replace('</summary>', ''))))

if __name__ == '__main__':
    unittest.main()

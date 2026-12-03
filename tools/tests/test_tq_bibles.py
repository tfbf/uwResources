"""Guardrail tests for en_utq (Translation Questions) and the plain ULT/UST Bibles (en_ult, ust).
Each mutation damages a valid build in one specific way; the matching check must fail."""
import glob, json, os, sys, tomllib, unittest
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, 'tool'))
import build_tq
from utnbuild import plainbible, typography
from utnbuild.bible import header
from utnbuild.install import book_index
from utnbuild.pipeline import versification, source_file

B = chr(92)
CFG = tomllib.load(open(os.path.join(ROOT, 'config', 'en.toml'), 'rb'))
LOCK = json.load(open(os.path.join(ROOT, 'sources', 'lock.json'), encoding='utf-8'))
S = lambda k: os.path.join(ROOT, 'sources', LOCK[k]['dir'])
VRS = os.path.join(os.path.dirname(CFG['tq']['paratext']), 'eng.vrs')

def tq_build(book):
    vch = versification(VRS, book)
    rows, fail = build_tq.read_tq(os.path.join(S('tq'), f'tq_{book}.tsv'), book, vch)
    hdr = header(open(source_file(S('ult'), book), encoding='utf-8').read())
    usfm, _ = typography.load(ROOT).apply(build_tq.render(book, rows, vch, hdr, 'T', 'v'))
    return rows, vch, usfm, fail

class TQ(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows, cls.vch, cls.usfm, cls.fail = tq_build('TIT')

    def test_valid(self):
        self.assertEqual(self.fail + build_tq.validate('TIT', self.usfm, self.rows, self.vch), [])

    def check(self, mutated, code):
        fails = build_tq.validate('TIT', mutated, self.rows, self.vch)
        self.assertTrue(any(f.startswith(code) for f in fails), fails[:3])

    def test_T1_missing_question(self):
        self.check(self.usfm.replace(B + 'zid y5pp' + B + 'zid*', ''), 'T1')

    def test_T2_wording(self):
        self.check(self.usfm.replace('Does God lie?', 'Does God ever lie?'), 'T2')
        self.check(self.usfm.replace(B + 'pi1 No.', B + 'pi1 Yes.'), 'T2')

    def test_T3_wrong_verse(self):                       # move question y5pp from 1:1 to 1:2
        lines = self.usfm.split('\n')
        i = next(k for k, l in enumerate(lines) if 'zid y5pp' in l)
        q, a = lines[i][len(B + 'v 1 '):], lines[i + 1]
        lines[i:i + 2] = [B + 'v 1']
        j = next(k for k, l in enumerate(lines) if l.startswith(B + 'v 2 '))
        lines[j + 2:j + 2] = [B + 'm ' + q, a]
        self.check('\n'.join(lines), 'T3')

    def test_T5_lost_verse(self):
        self.check(self.usfm.replace(B + 'v 5' + '\n', '', 1), 'T5')

    def test_T6_order(self):
        a = B + 'm' + '\n' + B + 'v 2 ' + B + 'zq When did God promise everlasting life to his chosen people?' + B + 'zq* ' + B + 'zid ymzh' + B + 'zid*'
        self.assertIn(a, self.usfm)
        i = self.usfm.index(a); j = self.usfm.index(B + 'm' + '\n' + B + 'v 3 ')
        block = self.usfm[i:j].split('\n')                     # \m, \v 2 q1, \pi1, \m q2, \pi1
        swapped = [block[0], B + 'v 2 ' + block[3][3:], block[4], B + 'm ' + block[1][5:], block[2]] + block[5:]
        self.check(self.usfm[:i] + '\n'.join(swapped) + self.usfm[j:], 'T6')

    def test_T4_bad_reference(self):
        import tempfile
        p = os.path.join(tempfile.mkdtemp(), 'tq_TIT.tsv')
        open(p, 'w', encoding='utf-8').write('\t'.join(build_tq.COLS) + '\n4:1\tzzzz\t\t\t0\tQ?\tA.\n1:3-99\tyyyy\t\t\t0\tQ?\tA.\n')
        _, fail = build_tq.read_tq(p, 'TIT', self.vch)
        self.assertEqual(sum(f.startswith('T4') for f in fail), 2, fail)

    def test_range_label(self):
        rows, vch, usfm, fail = tq_build('GEN')
        self.assertIn(B + 'v 7 ' + B + 'zrg 1:7-8' + B + 'zrg* ' + B + 'zq What did God make on the second day?', usfm)
        self.check_other = build_tq.validate('GEN', usfm.replace(B + 'zrg 1:7-8' + B + 'zrg* ', '', 1), rows, vch)
        self.assertTrue(any(f.startswith('T3') for f in self.check_other))

class PlainBible(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.src = open(source_file(S('ult'), 'TIT'), encoding='utf-8').read()
        cls.out = plainbible.strip(cls.src, B + 'id TIT test')

    def test_valid_and_clean(self):
        self.assertEqual(plainbible.check(self.src, self.out, 'TIT'), [])
        self.assertIn(B + 'v 1 Paul, a servant of God and an apostle of Jesus Christ,', self.out)
        self.assertNotIn('x-occurrence', self.out)

    def test_B1_text(self):
        for mut in (self.out.replace(' servant ', ' ', 1), self.out.replace('a servant', 'aservant', 1),
                    self.out.replace('{him}', 'him', 1)):
            self.assertTrue(any(f.startswith('B1') for f in plainbible.check(self.src, mut, 'TIT')))

    def test_B2_verses(self):
        fails = plainbible.check(self.src, self.out.replace(B + 'v 3 ', '', 1), 'TIT')
        self.assertTrue(any(f.startswith('B2') for f in fails))

    def test_B3_leftover(self):
        mut = self.out.replace('Paul', B + 'w Paul|x-occurrence="1"' + B + 'w*', 1)
        self.assertTrue(any(f.startswith('B3') for f in plainbible.check(self.src, mut, 'TIT')))

    def test_psalm_title_and_selah(self):
        src = open(source_file(S('ult'), 'PSA'), encoding='utf-8').read()
        out = plainbible.strip(src, B + 'id PSA test')
        self.assertEqual(plainbible.check(src, out, 'PSA'), [])
        self.assertIn(B + 'c 3' + '\n' + B + 'd A psalm of David', out)
        self.assertIn(B + 'qs Selah' + B + 'qs*', out)

    def test_ust_bridges(self):
        src = open(source_file(S('ust'), 'DEU'), encoding='utf-8').read()
        out = plainbible.strip(src, B + 'id DEU test')
        self.assertEqual(plainbible.check(src, out, 'DEU'), [])
        self.assertIn(B + 'v 2-3 ', out)

class Install(unittest.TestCase):
    def test_book_index(self):
        self.assertEqual([book_index(f) for f in ('01GENx', '39MALx', '41MATx', '67REVx', '94XXAx', 'A0FRTx')],
                         [1, 39, 40, 66, 93, 100])

if __name__ == '__main__':
    unittest.main()

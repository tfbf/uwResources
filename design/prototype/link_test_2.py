"""Link test, round 2.
  en_uta : scratch book XXA with two 'articles' (chapters 1 and 2) as link targets; BooksPresent flag for XXA
  en_utn : XXA chapter 7 with link variants pointing into en_uta (and the round-1 verse 8 without nesting)
Refuses if Paratext is running, if en_uta already has XXA, or if en_utn XXA already has chapter 7.
usage: link_test_2.py PARATEXT_PROJECTS_DIR"""
import os, re, subprocess, sys
root = sys.argv[1]
if 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower():
    sys.exit('REFUSED: close Paratext first')
B = '\\'
uta_dir, utn_dir = os.path.join(root, 'en_uta'), os.path.join(root, 'en_utn')
uta_book = os.path.join(uta_dir, '94XXAen_uta.SFM')
if os.path.exists(uta_book): sys.exit('REFUSED: en_uta already has XXA')
utn_xxa = os.path.join(utn_dir, '94XXAen_utn.SFM')
text = open(utn_xxa, 'rb').read().decode('utf-8').replace('\r\n', '\n').rstrip('\n')
if f'{B}c 7\n' in text: sys.exit('REFUSED: en_utn XXA already has chapter 7')
if f'{B}c 6\n' not in text: sys.exit('REFUSED: en_utn XXA chapter 6 (round 1) not found')

uta = f'''{B}id XXA SCRATCH link-test targets for en_utn (delete after the test)
{B}h tA link test
{B}mt1 tA link test (scratch)
{B}c 1
{B}s1 Article 1: Metaphor (test target)
{B}p {B}v 1 You arrived at en_uta XXA 1:1, the Metaphor test article.
{B}c 2
{B}s1 Article 2: Abstract Nouns (test target)
{B}p {B}v 1 You arrived at en_uta XXA 2:1, the Abstract Nouns test article.
'''
utn = f'''{B}c 7
{B}s1 LINK TEST 2 (scratch): links into en_uta; each should land on "Article 2: Abstract Nouns" in en_uta
{B}p {B}v 1 A, plain: {B}jmp Abstract Nouns|link-href="prj:en_uta XXA 2:1"{B}jmp*
{B}p {B}v 2 B, nested inside italics (current en_utn form): {B}it (See: {B}+jmp Abstract Nouns|link-href="prj:en_uta XXA 2:1"{B}+jmp*){B}it*
{B}p {B}v 3 C, italics closed around the link: {B}it (See:{B}it* {B}jmp Abstract Nouns|link-href="prj:en_uta XXA 2:1"{B}jmp*{B}it ){B}it*
{B}p {B}v 4 D, no italics at all: (See: {B}jmp Abstract Nouns|link-href="prj:en_uta XXA 2:1"{B}jmp*)
{B}p {B}v 5 E, round-1 verse 8 without nesting (should land on en_utn XXA 6:1): {B}jmp XXA 6:1|link-href="prj:en_utn XXA 6:1"{B}jmp*
{B}tr {B}tc1 {B}v 6 F, inside a table cell: {B}tc2 {B}jmp Abstract Nouns|link-href="prj:en_uta XXA 2:1"{B}jmp*
'''
open(uta_book, 'wb').write(uta.replace('\n', '\r\n').encode('utf-8'))
open(utn_xxa, 'wb').write((text + '\n' + utn).replace('\n', '\r\n').encode('utf-8'))

# en_uta Settings.xml: switch on XXA (book 93) in BooksPresent
sp = os.path.join(uta_dir, 'Settings.xml')
raw = open(sp, 'rb').read(); bom = raw.startswith(b'\xef\xbb\xbf'); s = raw.decode('utf-8-sig')
m = re.search(r'<BooksPresent>([01]+)</BooksPresent>', s)
bits = list(m.group(1)) if m else ['0'] * 123
bits[93 - 1] = '1'
bp = '<BooksPresent>' + ''.join(bits) + '</BooksPresent>'
s = s.replace(m.group(0), bp) if m else s.replace('</ScriptureText>', '  ' + bp + '\r\n</ScriptureText>')
open(sp, 'wb').write((b'\xef\xbb\xbf' if bom else b'') + s.encode('utf-8'))
print('round-2 link test written: en_uta XXA (2 chapters), en_utn XXA chapter 7 (6 links)')

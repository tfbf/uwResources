"""Append a link test (chapter 6) to the scratch book XXA in en_utn.
Refuses if XXA changed since it was last written (expected sha256 given), or if Paratext is running.
usage: add_link_test.py PROJECT_DIR expected_xxa_sha256"""
import hashlib, os, subprocess, sys
proj, expected = sys.argv[1], sys.argv[2]
if 'paratext' in subprocess.run(['tasklist'], capture_output=True, text=True).stdout.lower():
    sys.exit('REFUSED: close Paratext first')
p = os.path.join(proj, '94XXAen_utn.SFM')
raw = open(p, 'rb').read()
if hashlib.sha256(raw).hexdigest() != expected:
    sys.exit('REFUSED: XXA changed since it was last written')
text = raw.decode('utf-8').replace('\r\n', '\n').rstrip('\n')
if '\\c 6\n' in text:
    sys.exit('REFUSED: chapter 6 already exists')
B = '\\'
test = f'''{B}c 6
{B}s1 LINK TEST (scratch): click each blue link and note where it goes
{B}p {B}v 1 Anchor target A: {B}jmp Abstract Nouns (anchor target)|link-id="ta-figs-abstractnouns"{B}jmp* (links 5 and 6 should land here)
{B}p {B}v 2 Link 1, same project, chapter:verse: {B}jmp XXA 4:2|link-href="XXA 4:2"{B}jmp*
{B}p {B}v 3 Link 2, same project, another book: {B}jmp Titus 1:1|link-href="TIT 1:1"{B}jmp*
{B}p {B}v 4 Link 3, other project form (prj:), book ref: {B}jmp en_utn Ruth 1:1|link-href="prj:en_utn RUT 1:1"{B}jmp*
{B}p {B}v 5 Link 4, other project form (prj:), anchor: {B}jmp Abstract Nouns|link-href="prj:en_utn #ta-figs-abstractnouns"{B}jmp*
{B}p {B}v 6 Link 5, same project, anchor: {B}jmp Abstract Nouns|link-href="#ta-figs-abstractnouns"{B}jmp*
{B}p {B}v 7 Link 6, web address: {B}jmp tA Metaphor on Door43|link-href="https://git.door43.org/unfoldingWord/en_ta/src/tag/v92/translate/figs-metaphor/01.md"{B}jmp*
{B}p {B}v 8 Link 7, nested as in real notes: {B}it (See: {B}+jmp Abstract Nouns|link-href="prj:en_utn XXA 6:1"{B}+jmp*){B}it*
{B}p {B}v 9 Link 8, with a title attribute: {B}jmp Abstract Nouns|link-href="XXA 6:1" link-title="tA: Abstract Nouns"{B}jmp*
'''
new = text + '\n' + test
open(p, 'wb').write(new.replace('\n', '\r\n').encode('utf-8'))
print('chapter 6 added;', len(test.strip().split('\n')), 'lines')

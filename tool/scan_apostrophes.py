"""Classify every U+2019 / U+2018 / U+0027 in built output (or any USFM) by context, to design the
apostrophe rules.   usage: scan_apostrophes.py FILE..."""
import collections, re, sys, unicodedata

def cls(ch):
    if ch is None: return 'START/END'
    if ch.isspace(): return 'space'
    cat = unicodedata.category(ch)
    if cat.startswith('L'):
        n = unicodedata.name(ch, '')
        return 'Greek' if 'GREEK' in n else 'Hebrew' if 'HEBREW' in n else 'Latin'
    if cat.startswith('N'): return 'digit'
    if ch in '\\': return 'marker'
    return 'punct ' + ch

counts, examples = collections.Counter(), collections.defaultdict(list)
for path in sys.argv[1:]:
    text = open(path, encoding='utf-8').read()
    for m in re.finditer('[' + ''.join(map(chr, (0x2019, 0x2018, 0x27, 0x2BC))) + ']', text):
        i = m.start()
        before = text[i - 1] if i else None
        after = text[i + 1] if i + 1 < len(text) else None
        key = (f'U+{ord(m.group()):04X}', cls(before), cls(after))
        counts[key] += 1
        if len(examples[key]) < 4:
            examples[key].append(text[max(0, i - 18):i + 12].replace('\n', '⏎'))
for k, n in counts.most_common():
    print(f'{n:5}  {k[0]}  before={k[1]:10} after={k[2]:10}  e.g. ' + ' | '.join(examples[k]))

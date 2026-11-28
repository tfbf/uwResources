"""Rule-based transliteration (prototype).
Greek: SBL Handbook (academic) style without accents.
Hebrew: SBL general-purpose style (readable, no diacritics)."""
import re, unicodedata

# ---------------- Greek ----------------
G = {'α': 'a', 'β': 'b', 'γ': 'g', 'δ': 'd', 'ε': 'e', 'ζ': 'z', 'η': 'ē', 'θ': 'th', 'ι': 'i', 'κ': 'k',
     'λ': 'l', 'μ': 'm', 'ν': 'n', 'ξ': 'x', 'ο': 'o', 'π': 'p', 'ρ': 'r', 'σ': 's', 'ς': 's', 'τ': 't',
     'υ': 'y', 'φ': 'ph', 'χ': 'ch', 'ψ': 'ps', 'ω': 'ō'}
SUBSCRIPT = {'a': 'ą', 'ē': 'ę̄', 'ō': 'ǭ'}
DIPH = {('α', 'υ'), ('ε', 'υ'), ('η', 'υ'), ('ο', 'υ'), ('υ', 'ι'), ('α', 'ι'), ('ε', 'ι'), ('ο', 'ι')}

def greek(word):
    d = unicodedata.normalize('NFD', word)
    # split into letters with their combining marks
    letters = []
    for ch in d:
        if unicodedata.combining(ch) and letters:
            letters[-1][1].add(ch)
        else:
            letters.append([ch, set()])
    out, i = [], 0
    while i < len(letters):
        ch, marks = letters[i]
        low = ch.lower(); cap = ch != low
        if low not in G:
            out.append(ch if ch not in '’\'' else '’'); i += 1; continue
        nxt = letters[i + 1] if i + 1 < len(letters) else None
        # diphthong: breathing sits on the 2nd vowel
        if nxt and (low, nxt[0].lower()) in DIPH and '̈' not in nxt[1]:
            pair = low, nxt[0].lower()
            t = {'αυ': 'au', 'ευ': 'eu', 'ηυ': 'ēu', 'ου': 'ou', 'υι': 'yi', 'αι': 'ai', 'ει': 'ei', 'οι': 'oi'}[''.join(pair)]
            if '̔' in nxt[1] or '̔' in marks: t = 'h' + t
            out.append(t.capitalize() if cap else t); i += 2; continue
        if low == 'γ' and nxt and nxt[0].lower() in 'γκξχ':
            t = 'n'
        elif low == 'ρ' and '̔' in marks:
            t = 'rh'
        else:
            t = G[low]
            if 'ͅ' in marks: t = SUBSCRIPT.get(t, t)
            if '̔' in marks: t = 'h' + t
            if low == 'υ' and out and out[-1][-1:] in ('a', 'e', 'ē', 'o') and False: t = 'u'
        out.append(t.capitalize() if cap else t); i += 1
    return unicodedata.normalize('NFC', ''.join(out))

# ---------------- Hebrew ----------------
CONS = {'א': '', 'ב': 'v', 'ג': 'g', 'ד': 'd', 'ה': 'h', 'ו': 'v', 'ז': 'z', 'ח': 'kh', 'ט': 't', 'י': 'y',
        'כ': 'kh', 'ך': 'kh', 'ל': 'l', 'מ': 'm', 'ם': 'm', 'נ': 'n', 'ן': 'n', 'ס': 's', 'ע': '', 'פ': 'f',
        'ף': 'f', 'צ': 'ts', 'ץ': 'ts', 'ק': 'q', 'ר': 'r', 'ש': 'sh', 'ת': 't'}
HARD = {'ב': 'b', 'כ': 'k', 'ך': 'k', 'פ': 'p', 'ף': 'p'}
BGDKPT = set('בגדכךפףת')
VOW = {'ַ': 'a', 'ָ': 'a', 'ֲ': 'a', 'ֶ': 'e', 'ֵ': 'e', 'ֱ': 'e', 'ִ': 'i',
       'ֹ': 'o', 'ֺ': 'o', 'ֻ': 'u', 'ֳ': 'o', 'ׇ': 'o'}
LONG = {'ָ', 'ֵ', 'ֹ', 'ֺ'}
SHEWA, DAGESH, SHIN, SIN, METEG = 'ְ', 'ּ', 'ׁ', 'ׂ', 'ֽ'

def hebrew(word):
    w = unicodedata.normalize('NFD', word)
    w = re.sub('[֑-֯⁠׃׀ֿ]', '', w)   # cantillation, word joiner, sof pasuq, paseq, rafe
    w = w.replace('־', '-')                                     # maqaf
    units = []                                                       # [consonant, marks]
    for ch in w:
        if 'א' <= ch <= 'ת':
            units.append([ch, set()])
        elif units and ('ְ' <= ch <= 'ׇ'):
            units[-1][1].add(ch)
        else:
            units.append([ch, None])                                 # hyphen etc.
    out = []
    prev_vowel = None; prev_meteg = False; prev_shewa = False; word_start = True; prev_prefix = False
    n = len(units)
    for i, (c, m) in enumerate(units):
        if m is None:
            out.append(c); word_start = True; prev_vowel = None; prev_shewa = False; prev_prefix = False; continue
        is_prefix = word_start and c in ('ו', 'ה') and 'ַ' in m
        last = all(units[j][1] is None for j in range(i + 1, n)) or i == n - 1
        vowels = [v for v in m if v in VOW]
        # mater lectionis: yod after hireq/tsere/segol, he at word end with no vowel/mappiq
        if c == 'י' and not vowels and SHEWA not in m and DAGESH not in m and prev_vowel in ('ִ', 'ֵ', 'ֶ'):
            continue
        if c == 'ה' and last and not vowels and DAGESH not in m:
            continue
        if c == 'ו' and 'ֹ' in m and not [v for v in m if v in VOW and v != 'ֹ'] and prev_vowel is None and not word_start:
            out.append('o'); prev_vowel = 'ֹ'; prev_shewa = False; continue
        if c == 'ו' and DAGESH in m and not vowels and not word_start and prev_vowel is None and not prev_shewa:
            out.append('u'); prev_vowel = 'ֻ'; continue
        if c == 'ו' and DAGESH in m and not vowels and word_start:
            out.append('u'); prev_vowel = 'ֻ'; word_start = False; continue
        if c == 'ש':
            t = 's' if SIN in m else 'sh'
        else:
            t = CONS[c]
        dag = DAGESH in m
        if dag and c in HARD: t = HARD[c]
        forte = dag and not word_start and prev_vowel is not None and not (c == 'ה' and last)
        if forte and t: t = t * 2 if len(t) == 1 else t[0] + t if t != 'sh' and t != 'ts' else t + t
        # vowel
        if vowels:
            v = VOW[vowels[0]]
            if last and c in ('ח', 'ע', 'ה') and vowels[0] == 'ַ':      # furtive patah
                out.append(v + t)
            else:
                out.append(t + v)
            prev_vowel = vowels[0]; prev_shewa = False
        elif SHEWA in m:
            # after word-initial וַ (wayyiqtol) or הַ (article) the consonant is (virtually) doubled,
            # so its shewa is vocal even when the dagesh is dropped (e.g. וַיְהִי vayehi)
            vocal = (word_start or forte or prev_meteg or prev_shewa or (prev_vowel in LONG) or prev_prefix) and not last
            out.append(t + ('e' if vocal else ''))
            prev_shewa = not vocal; prev_vowel = None if not vocal else 'ְ'
        else:
            out.append(t); prev_vowel = None; prev_shewa = False
        prev_meteg = METEG in m
        prev_prefix = is_prefix
        word_start = False
    s = ''.join(out)
    return s[:1].upper() + s[1:] if word[:1] in () else s

def translit(word, lang):
    return greek(word) if lang == 'grc' else hebrew(word)

if __name__ == '__main__':
    import sys
    lang = sys.argv[1]
    for w in sys.argv[2:]: print(w, '→', translit(w, lang))

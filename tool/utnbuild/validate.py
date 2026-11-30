"""Guardrails. Works on the generated USFM text only (re-parsed independently of the renderer)
plus the source TSV rows. Every check returns a list of failures; warnings are listed separately.

  Q2  every TSV note appears exactly once (by ID), nothing extra
  Q3  note wording unchanged (USFM -> plain text vs Markdown -> plain text, independent paths)
  Q4  every note at its TSV location, in TSV order within a verse
  Q5  valid USFM for Paratext: known markers, balanced character markers, table cells contiguous and ≤ 12,
      chapters/verses complete and in order against the project versification
  Q6  no conversion leftovers
  Q7  NFC, no unexpected characters (scripts outside Latin/Greek/Hebrew/punctuation), no invisible characters
  Q8  quote resolution (reported: unresolved = failure, partial = warning)
  Q9  every tA/tW reference resolved to a title
  Q16 interlinear blocks complete: 4 rows, equal width
"""
import re, unicodedata

B = '\\'
CHAR_MARKERS = ['bd', 'it', 'jmp', 'zid', 'zol', 'zgl', 'ztl', 'zus', 'tl', 'zlb', 'zbd']
LEFTOVERS = ['**', '[[', ']]', 'rc://', '](', '\\n', '<br', '<b>', '</', '&nbsp;', B + 'ts' + B + '*', '\u2060']

def known_markers(*sty_texts):
    s = set()
    for t in sty_texts:
        s |= set(re.findall(r'(?m)^\\Marker (\S+)', t))
    return s

def _plain_usfm(s):
    s = s.replace('ʼ', '’')          # apostrophe rules (rules/apostrophes.toml) are not text changes
    s = re.sub(r'\|link-href="[^"]*"', '', s)   # link targets are not text
    s = re.sub(r'\\zid [^\\]*\\zid\*', '', s)
    s = re.sub(r'(?m)^\\[a-z]+\d* ?', ' ', s)                  # paragraph markers start a new paragraph: a space
    s = re.sub(r'\\\+?[a-z]+\d*\*', '', s)                      # closing character markers add nothing
    s = re.sub(r'\\\+?[a-z]+\d* ?', '', s)                      # opening markers + their separator space
    return s

def _norm_ws(s):
    s = s.replace('\u00a0', ' ')
    s = re.sub(r'\s+', ' ', s).strip()
    s = re.sub(r'\s+([,.;:!?’”)])', r'\1', s)
    s = re.sub(r'([(“‘])\s+', r'\1', s)
    return s

def _plain_md(md, titles):
    """independent Markdown -> plain text (must equal the USFM plain text of the note)"""
    s = re.sub(r'(^|\\n)\s*[*+-]\s+', r'\1', md)                    # outline bullets (kept numbers stay, as in USFM)
    s = s.replace('\\n', ' ')
    s = re.sub(r'\[\[(rc://[^\]]+)\]\]', lambda m: titles.rc(m.group(1)) or m.group(0), s)
    s = re.sub(r'\[([^\[\]]+)\]\((https?://[^)]+)\)',
               lambda m: m.group(2) if m.group(1).strip() == m.group(2) else f'{m.group(1)} ({m.group(2)})', s)
    s = re.sub(r'\[([^\[\]]+)\]\([^)]*\)', r'\1', s)
    s = s.replace('**', '')
    s = re.sub(r'\[([^\[\]]+)\]', r'“\1”', s)
    s = re.sub(r'^#+\s*', '', s); s = re.sub(r'\s#+\s+', ' ', s)
    return _norm_ws(s)

ALLOWED_RANGES = [(0x20, 0x7E), (0xA0, 0x24F), (0x2B0, 0x36F), (0x370, 0x3FF), (0x1E00, 0x1FFF),
                  (0x2000, 0x206F), (0x0591, 0x05F4), (0x20AC, 0x20AC), (0x2122, 0x2122), (0x2190, 0x2193),
                  (0x00AE, 0x00AE)]
INVISIBLE = {0x200B, 0x200C, 0x200D, 0x200E, 0x200F, 0x2060, 0xFEFF, 0x00AD}

def check_lines(book, usfm, known, max_cells=12, leftovers=None, extra_chars=()):
    """Q5 (markers, balance, tables) · Q6 (leftovers) · Q7 (NFC, apostrophes, characters), line by line"""
    fail = []
    for i, line in enumerate(usfm.split('\n'), 1):
        for m in re.findall(r'\\\+?([a-z0-9]+(?:-[a-z0-9]+)?)\*?', line):
            if m not in known: fail.append(f'Q5 {book} line {i}: unknown marker \\{m}')
        for cm in CHAR_MARKERS:
            o = len(re.findall(r'\\\+?%s[ |]' % cm, line)); c = len(re.findall(r'\\\+?%s\*' % cm, line))
            if o != c: fail.append(f'Q5 {book} line {i}: unbalanced \\{cm} ({o} open, {c} close)')
        if line.startswith(B + 'tr '):
            for kind in ('tc', 'th'):
                cols = [int(x) for x in re.findall(r'\\%s(\d+) ' % kind, line)]
                if cols != list(range(1, len(cols) + 1)): fail.append(f'Q5 {book} line {i}: table cells not contiguous {cols}')
                if cols and max(cols) > max_cells: fail.append(f'Q5 {book} line {i}: {max(cols)} table cells (max {max_cells})')
        for bad in (leftovers if leftovers is not None else LEFTOVERS):
            if bad in line: fail.append(f'Q6 {book} line {i}: leftover {bad!r}')
        if re.search(r'\\(?![+a-z])', line): fail.append(f'Q6 {book} line {i}: stray backslash')
        if unicodedata.normalize('NFC', line) != line: fail.append(f'Q7 {book} line {i}: not NFC')
        if re.search(r'(?<=[^\W\d_])’(?=[^\W\d_])', line):
            fail.append(f'Q7 {book} line {i}: U+2019 used as word-medial apostrophe (should be U+02BC)')
        for ch in line:
            cp = ord(ch)
            if cp in INVISIBLE: fail.append(f'Q7 {book} line {i}: invisible character U+{cp:04X}'); break
            if ch not in extra_chars and not any(a <= cp <= b for a, b in ALLOWED_RANGES):
                fail.append(f'Q7 {book} line {i}: unexpected character U+{cp:04X} {unicodedata.name(ch, "?")}'); break
    return fail

def is_vn(n):
    """verse note (incl. Psalm-title 'front' notes), as opposed to an introduction"""
    return isinstance(n.verse, int) or n.verse == 'front'

def validate_book(book, usfm, notes, info, titles, known, vrs_chapters, max_cells=12, known_unresolved=frozenset()):
    """known_unresolved: note IDs whose quote is known not to match the original text upstream
    (rules/tn_upstream.toml, e.g. Ketiv/Qere); they are warnings, and listed IDs that DO resolve fail as stale"""
    fail, warn = [], []
    lines = usfm.split('\n')

    # ---------- Q5 / Q6 / Q7 per line ----------
    fail += check_lines(book, usfm, known, max_cells)
    for i, line in enumerate(lines, 1):
        if re.search(r'\\(zol|ztl) [^\\]*’', line):
            fail.append(f'Q7 {book} line {i}: U+2019 in Greek/Hebrew or transliteration cell (elision should be U+02BC)')

    # ---------- re-parse structure ----------
    ch, v = 'front', None
    found = {}            # id -> (chapter, verse-or-'intro', order index, block text)
    order = []
    chapters_seen, verses_seen = [], {}
    cur_id, cur_lines = None, []
    def close():
        if cur_id: found[cur_id] = found[cur_id][:3] + ('\n'.join(cur_lines),)
    for line in lines:
        mc = re.match(r'\\c (\d+)$', line)
        mv = re.match(r'\\v (\d+) ', line)
        if mc:
            close(); cur_id = None
            ch, v = int(mc.group(1)), 'intro'; chapters_seen.append(ch); verses_seen[ch] = []
            continue
        if mv:
            close(); cur_id = None
            v = int(mv.group(1)); verses_seen[ch].append(v); continue
        if line.startswith(B + 'ipi ' + B + 'it Source:'):      # attribution line ends the book intro
            close(); cur_id = None; continue
        if line.startswith(B + 'm ' + B + 'bd ULT ') and '(title)' in line:   # Psalm title line ends the chapter intro
            close(); cur_id = None; continue
        mz = re.search(r'\\zid (\S+)\\zid\*', line)
        if mz:
            close()
            nid = mz.group(1)
            if nid in found: fail.append(f'Q2 {book}: note {nid} appears more than once')
            found[nid] = (ch, v, len(order), ''); order.append(nid)
            cur_id, cur_lines = nid, [line]
            continue
        if cur_id: cur_lines.append(line)
    close()

    # Q5 chapter/verse completeness against versification
    if chapters_seen != list(range(1, len(vrs_chapters) + 1)):
        fail.append(f'Q5 {book}: chapters {chapters_seen} vs versification 1..{len(vrs_chapters)}')
    for c, nv in enumerate(vrs_chapters, 1):
        if verses_seen.get(c) != list(range(1, nv + 1)):
            fail.append(f'Q5 {book} {c}: verses {verses_seen.get(c)} vs versification 1..{nv}')

    # ---------- Q2 / Q4 ----------
    src_ids = [n.id for n in notes]
    if len(set(src_ids)) != len(src_ids): fail.append(f'Q2 {book}: duplicate IDs in the source TSV')
    missing = [x for x in src_ids if x not in found]
    extra = [x for x in found if x not in set(src_ids)]
    if missing: fail.append(f'Q2 {book}: {len(missing)} notes missing from output: {missing[:10]}')
    if extra: fail.append(f'Q2 {book}: {len(extra)} unexpected notes in output: {extra[:10]}')
    last_pos = {}
    for n in notes:
        if n.id not in found: continue
        fch, fv, pos, block = found[n.id]
        exp_ch = n.chapter
        exp_v = 'intro' if n.verse in ('intro', 'front') else n.verse      # Psalm-title notes sit before  1
        if n.chapter == 'front': exp_ch, exp_v = 'front', None
        if (fch, fv) != (exp_ch, exp_v):
            fail.append(f'Q4 {book} {n.id}: at {fch}:{fv}, TSV says {n.ref}')
        key = (exp_ch, exp_v)
        if key in last_pos and pos < last_pos[key]:
            fail.append(f'Q4 {book} {n.id}: order within {n.ref} differs from TSV')
        last_pos[key] = pos

        # ---------- Q3 text fidelity ----------
        if is_vn(n):
            body = [l for l in block.split('\n') if l.startswith(B + 'm') or l.startswith(B + 'tr ' + B + 'tc1 ' + B + 'bd Alternate')]
            u = _norm_ws(_plain_usfm('\n'.join(body)))
            see = titles.support(n.sref)
            if see:                                   # T5 adds "(See: <title>)"; it is not in the source note
                target = f'(See: {see})'
                k = u.rfind(target)
                if k < 0: fail.append(f'Q9 {book} {n.id}: SupportReference "{see}" not shown')
                else: u = _norm_ws(u[:k] + u[k + len(target):])
            s = _plain_md(n.note, titles)
            if u != s:
                k = next((j for j in range(min(len(u), len(s))) if u[j] != s[j]), min(len(u), len(s)))
                fail.append(f'Q3 {book} {n.id}: text differs at char {k}: usfm …{u[max(0,k-30):k+30]!r} vs source …{s[max(0,k-30):k+30]!r}')
        else:
            u = _norm_ws(_plain_usfm(block))
            s = _plain_md(n.note, titles)
            if u != s:
                k = next((j for j in range(min(len(u), len(s))) if u[j] != s[j]), min(len(u), len(s)))
                fail.append(f'Q3 {book} {n.id} (intro): text differs at char {k}: usfm …{u[max(0,k-30):k+30]!r} vs source …{s[max(0,k-30):k+30]!r}')

        # ---------- Q8 ----------
        inf = info.get(n.id)
        if is_vn(n) and inf:
            if not inf["ok"] and f"{book} {n.id}" in known_unresolved:
                warn.append(f'Q8 {book} {n.id} {n.ref}: known upstream mismatch, quote shown in Hebrew/Greek')
            elif inf["ok"] and f"{book} {n.id}" in known_unresolved:
                fail.append(f'Q8 {book} {n.id}: listed in rules/tn_upstream.toml but now resolves (stale entry)')
            elif not inf['ok']: fail.append(f'Q8 {book} {n.id} {n.ref}: quote not resolved: {"; ".join(inf["issues"])}')
            else:
                for iss in inf['issues']: warn.append(f'Q8 {book} {n.id} {n.ref}: {iss}')

        # ---------- Q16 interlinear rows ----------
        if is_vn(n):
            rows = [l for l in block.split('\n') if re.match(r'\\tr \\tc1 \\zlb (Greek|Hebrew ←|Translit\.|ULT|UST)\\zlb\*', l)]
            if inf and inf['ok'] and not inf.get('general'):
                if len(rows) == 0 or len(rows) % 4:
                    fail.append(f'Q16 {book} {n.id}: interlinear has {len(rows)} rows (expected blocks of 4)')
                for b0 in range(0, len(rows) - len(rows) % 4, 4):
                    widths = {len(re.findall(r'\\tc\d+ ', r)) for r in rows[b0:b0 + 4]}
                    if len(widths) != 1: fail.append(f'Q16 {book} {n.id}: interlinear rows differ in width {widths}')
                ust_row = ' '.join(r for r in rows if r.startswith('\\tr \\tc1 \\zlb UST'))
                if ust_row and not re.search(r'\\zus (?!—\\zus\*)', ust_row):
                    warn.append(f'Q17 {book} {n.id} {n.ref}: no UST words for this quote')

    # ---------- Q9 ----------
    for m in sorted(titles.missing):
        fail.append(f'Q9 {book}: no title found for {m}')

    # ---------- QL: links into en_uta / en_utw resolve to an active chapter of the registry ----------
    reg = getattr(titles, 'registry', None)
    if reg:
        active = {(titles.projects[c], r['book'], int(r['chapter'])) for (c, _), r in reg.items() if r['status'] == 'active'}
        for href in re.findall(r'link-href="([^"]*)"', usfm):
            m = re.fullmatch(r'prj:(\S+) (XX[A-G]) (\d+):1', href)
            if not m or (m.group(1), m.group(2), int(m.group(3))) not in active:
                fail.append(f'QL {book}: link {href} does not point to an active article')
        if re.search(r'\\\+?jmp [^|\\]*\\\+?jmp\*', usfm):
            warn.append(f'QL {book}: some tA/tW references have no link (article not in the registry)')
    return fail, warn

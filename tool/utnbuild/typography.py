"""Deterministic typography rules loaded from rules/*.toml (currently: apostrophes.toml).

apply(text) -> (new_text, decisions)
  decisions: list of (rule id, line number, context, result) for rules a person may want to review (APOS-3)."""
import os, re, tomllib

OPEN, CLOSE, APOS = '‘', '’', 'ʼ'

def _is_letter(ch):
    return ch is not None and ch.isalpha()

class Rules:
    def __init__(self, path):
        with open(path, 'rb') as f: self.cfg = tomllib.load(f)
        self.rules = self.cfg.get('rule', [])
        self.exceptions = [e for e in self.cfg.get('exception', []) if e.get('text')]

    def apply(self, text):
        decisions = []
        for e in self.exceptions:
            text = text.replace(e['text'], e['replace'])
        for r in self.rules:
            if r['type'] == 'regex':
                text = re.sub(r['pattern'], r['replace'], text)
            elif r['type'] == 'span':
                for sp in r['spans']:
                    text = re.sub(r'(\\%s )(.*?)(\\%s\*)' % (sp, sp),
                                  lambda m: m.group(1) + re.sub(r['pattern'], r['replace'], m.group(2)) + m.group(3), text)
            elif r['type'] == 'pairing':
                lines = text.split('\n')
                for n, line in enumerate(lines):
                    lines[n] = self._pair(line, r['id'], n + 1, decisions)
                text = '\n'.join(lines)
            else:
                raise ValueError('unknown rule type ' + r['type'])
        return text, decisions

    @staticmethod
    def _pair(line, rid, lineno, decisions):
        out, open_count = [], 0
        for i, ch in enumerate(line):
            if ch == OPEN:
                open_count += 1
            elif ch == CLOSE:
                before = line[i - 1] if i else None
                after = line[i + 1] if i + 1 < len(line) else None
                if _is_letter(before) and not _is_letter(after):          # word-final after a letter
                    if open_count:
                        open_count -= 1; result = 'closing quote'
                    else:
                        ch = APOS; result = 'apostrophe'
                    decisions.append((rid, lineno, line[max(0, i - 25):i + 15], result))
                elif not _is_letter(before):                               # after punctuation/space: a closer
                    open_count = max(0, open_count - 1)
            out.append(ch)
        return ''.join(out)

def load(root):
    return Rules(os.path.join(root, 'rules', 'apostrophes.toml'))

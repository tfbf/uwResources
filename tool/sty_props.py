"""List TextType/TextProperties of markers in a Paratext stylesheet (to choose properties for custom markers).
usage: sty_props.py STYFILE [marker ...]   (no markers: list every marker whose properties mention 'nonvernacular')"""
import re, sys
t = open(sys.argv[1], encoding='utf-8-sig').read()
want = set(sys.argv[2:])
for blk in re.split(r'\n(?=\\Marker )', t):
    m = re.match(r'\\Marker (\S+)', blk)
    if not m: continue
    tt = re.search(r'\\TextType (.*)', blk); tp = re.search(r'\\TextProperties (.*)', blk)
    tt = tt.group(1).strip() if tt else '-'; tp = tp.group(1).strip() if tp else '-'
    if (want and m.group(1) in want) or (not want and 'nonvernacular' in tp):
        print(f'{m.group(1):8} TextType={tt:12} TextProperties={tp}')

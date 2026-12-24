# -*- coding: utf-8 -*-
"""Apply the sort-key mapping to a copy of Topology_by_Munkres.idx.

Rewrites only the sort part of each index key (never touches pages, encaps or
displays) and writes a new .idx to --out.  Standalone copy for the repository:
canonicalization lives in index_canon.py (identical to the original
工程化/kp/index_quality_audit.canon used when mapping_full.json was generated).

Usage:
  python apply_sort_keys.py --out build/sorted.idx
  python apply_sort_keys.py --out build/rule_only.idx --mode rule_only
  python apply_sort_keys.py --out build/x.idx --mapping mapping_full.json
"""
import sys, json, re, argparse, os, collections
sys.stdout.reconfigure(encoding='utf-8')
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from index_canon import canon as _canon
BS = chr(92)
IDXENTRY = BS + 'indexentry{'
WORK = HERE
FORMAL_IDX = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'Topology_by_Munkres.idx')

def ck(t):
    if t == 'd̃': return 'dtilde'
    k = _canon(t)
    if k == 'dbar': k = 'dtilde'
    return k

def split_entry(line):
    assert line.startswith(IDXENTRY), line
    i = len(IDXENTRY); depth=1; j=i
    while j < len(line):
        c=line[j]
        if c==BS: j+=2; continue
        if c=='{': depth+=1
        elif c=='}':
            depth-=1
            if depth==0: break
        j+=1
    return line[i:j], line[j+1:]

def split_key_top(key):
    depth=0
    for idx,c in enumerate(key):
        if c=='{': depth+=1
        elif c=='}': depth-=1
        elif c=='|' and depth==0: return key[:idx], key[idx:]
    return key, ''

def split_sort_disp(part):
    depth=0
    for idx,c in enumerate(part):
        if c=='{': depth+=1
        elif c=='}': depth-=1
        elif c=='@' and depth==0: return part[:idx], part[idx+1:]
    return '', part

def build_lookups(mapping):
    top={item['canon']:item['key'] for item in mapping['top']}
    sub={}
    for pc,items in mapping['sub'].items():
        for it in items:
            sub[(pc,it['canon'])]=it['key']
    return top,sub

def rewrite_line(line, top_lookup, sub_lookup, rule_only=False, full_map=None):
    key, page = split_entry(line)
    body, encap = split_key_top(key)
    # split levels on top-level '!'
    levels=[]; cur=''; depth=0
    for c in body:
        if c=='{': depth+=1
        elif c=='}': depth-=1
        if c=='!' and depth==0:
            levels.append(cur); cur=''
        else: cur+=c
    levels.append(cur)
    parsed=[split_sort_disp(x) for x in levels]
    newparts=[]
    changed=False
    for li,(oldsort,disp) in enumerate(parsed):
        if li==0:
            c=ck(disp)
            nk=top_lookup.get(c)
        else:
            pc=ck(parsed[0][1]); c=ck(disp)
            nk=sub_lookup.get((pc,c))
        if nk is None:
            raise SystemExit(f'NO KEY for level{li} display={disp!r}')
        if rule_only and full_map is not None:
            # revert to rule base key for book_override entries
            if li==0:
                it=full_map['_top_by_canon'].get(ck(disp))
                if it and it['rule']=='book_override': nk=it['base']
            else:
                pit=full_map['_sub_by_key'].get((ck(parsed[0][1]),ck(disp)))
                if pit and pit['rule']=='book_override': nk=pit['base']
        if nk == disp:
            newparts.append(disp)
        else:
            newparts.append(f'{nk}@{disp}')
        if newparts[-1] != levels[li]:
            changed=True
    newkey='!'.join(newparts)+encap
    if not changed:
        return line, False
    return IDXENTRY + newkey + '}' + page, True

def main():
    ap=argparse.ArgumentParser()
    ap.add_argument('--out', required=True)
    ap.add_argument('--mapping', default=os.path.join(HERE,'mapping_full.json'))
    ap.add_argument('--mode', default='full', choices=['full','rule_only'])
    ap.add_argument('--idx', default=FORMAL_IDX)
    a=ap.parse_args()
    outp=os.path.abspath(a.out)
    if os.path.normcase(outp) == os.path.normcase(os.path.abspath(a.idx)):
        raise SystemExit('refusing to overwrite the input .idx; choose a different --out')
    mapping=json.load(open(a.mapping,encoding='utf-8'))
    top_lookup, sub_lookup = build_lookups(mapping)
    fm=None
    if a.mode=='rule_only':
        fm={'_top_by_canon':{it['canon']:it for it in mapping['top']},
            '_sub_by_key':{(pc,it['canon']):it for pc,its in mapping['sub'].items() for it in its}}
    lines=open(a.idx,encoding='utf-8').read().splitlines()
    out=[]; nchg=0
    for l in lines:
        nl, ch = rewrite_line(l, top_lookup, sub_lookup, rule_only=(a.mode=='rule_only'), full_map=fm)
        out.append(nl)
        if ch: nchg+=1
    os.makedirs(os.path.dirname(outp), exist_ok=True)
    open(outp,'w',encoding='utf-8',newline='\n').write('\n'.join(out)+'\n')
    print(f'{a.mode}: wrote {outp}; lines={len(lines)} changed={nchg}')

if __name__=='__main__':
    main()

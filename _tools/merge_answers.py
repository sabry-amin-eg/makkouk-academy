#!/usr/bin/env python3
"""Merge /downloads/answers-CODE-*.md into lesson-text references and regenerate KEY files.

Handles both answer formats: a markdown table (| # | question | answer | evidence |)
and `## سN: question` sections. Only fills empty references, so re-running is safe.
Usage: python3 _tools/merge_answers.py [CODE ...]
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/05_Reference_Answers')


def load(code):
    p = os.path.join(ROOT, 'lesson-text/%s.js' % code)
    t = open(p, encoding='utf-8').read()
    k = t.find('lessonText["%s"]=' % code)
    i = t.find('{', k)
    j = t.rfind('}')
    return p, t, k, i, j, json.loads(t[i:j + 1])


def save(p, t, k, i, j, o):
    open(p, 'w', encoding='utf-8').write(t[:i] + json.dumps(o, ensure_ascii=False) + t[j + 1:])


def parse(path):
    txt = open(path, encoding='utf-8').read()
    out = {}
    for line in txt.split('\n'):
        if line.startswith('| '):
            c = [x.strip() for x in line.strip().strip('|').split('|')]
            if len(c) >= 3 and re.match(r'^\d+$', c[0]):
                out[int(c[0])] = c[2]
    for sec in re.split(r'(?m)^## ', txt)[1:]:
        h = sec.split('\n', 1)[0]
        m = re.match(r'^س(\d+):', h)
        if m:
            body = sec.split('\n', 1)[1].strip() if '\n' in sec else ''
            if body:
                out.setdefault(int(m.group(1)), body)
    return out


def regen_key(code, qs):
    kp = os.path.join(KEYS, '%s_KEY.md' % code)
    if not os.path.exists(kp):
        return False
    txt = open(kp, encoding='utf-8').read()
    parts = re.split(r'(?m)^## ', txt)
    head, blocks = parts[0], parts[1:]
    heads, other = {}, []
    for b in blocks:
        h = b.split('\n', 1)[0]
        m = re.match(r'^س(\d+):', h)
        if m:
            heads[int(m.group(1))] = h
        else:
            other.append(b)
    out = [head]
    for idx, q in enumerate(qs, 1):
        h = heads.get(idx, 'س%d: %s' % (idx, q.get('question', '')))
        out.append('## ' + h + '\n' + (q.get('reference') or '').strip() + '\n\n')
    for b in other:
        out.append('## ' + b.rstrip('\n') + '\n\n')
    open(kp, 'w', encoding='utf-8').write(''.join(out).rstrip('\n') + '\n')
    return True


def main():
    wanted = set(sys.argv[1:])
    merged = []
    for path in sorted(glob.glob('/downloads/answers-*.md')):
        code = re.search(r'answers-(D\d+)', path).group(1)
        if wanted and code not in wanted:
            continue
        ans = parse(path)
        if not ans:
            continue
        p, t, k, i, j, o = load(code)
        qs = o.get('questions') or []
        n = 0
        for num, body in ans.items():
            if num > len(qs) or not body:
                continue
            it = qs[num - 1]
            if isinstance(it, str):
                it = {'id': '%s-Q%d' % (code, num), 'question': it, 'type': 'open', 'reference': ''}
                qs[num - 1] = it
            if (it.get('reference') or '').strip():
                continue
            it['reference'] = body
            n += 1
        if not n:
            continue
        o['questions'] = qs
        save(p, t, k, i, j, o)
        regen_key(code, qs)
        merged.append((code, n))

    tot = empty = 0
    files = set()
    for p in sorted(glob.glob(os.path.join(ROOT, 'lesson-text/*.js'))):
        code = re.search(r'(D\d+)\.js', p).group(1)
        t = open(p, encoding='utf-8').read()
        k = t.find('lessonText["%s"]=' % code)
        i = t.find('{', k)
        j = t.rfind('}')
        o = json.loads(t[i:j + 1])
        for x in (o.get('questions') or []):
            tot += 1
            if not (x.get('reference') or '').strip():
                empty += 1
                files.add(code)
    print('merged:', merged)
    print('EMPTY %d FILES %d TOTAL %d' % (empty, len(files), tot))


if __name__ == '__main__':
    main()

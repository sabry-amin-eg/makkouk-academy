#!/usr/bin/env python3
"""Rotate multiple-choice option order so answer positions vary.

Never changes which answer is correct: it only moves the correct option to a
different index and updates the answer index. Option texts are untouched.

Usage: python3 _tools/rotate_answers.py CODE:PATTERN [CODE:PATTERN ...]
  PATTERN is four digits, the target answer index per question, cycled.
Example: python3 _tools/rotate_answers.py D537:2031 D541:1302
"""
import json
import re
import sys

ROOT = __import__('os').path.dirname(__import__('os').path.dirname(__import__('os').path.abspath(__file__)))


def load(code):
    p = '%s/lesson-text/%s.js' % (ROOT, code)
    t = open(p, encoding='utf-8').read()
    k = t.find('lessonText["%s"]=' % code)
    i = t.find('{', k)
    j = t.rfind('}')
    return p, t, i, j, json.loads(t[i:j + 1])


def main(argv):
    for arg in argv[1:]:
        code, _, pat = arg.partition(':')
        if not re.fullmatch(r'[0-3]{4}', pat):
            sys.exit('%s: pattern must be four digits 0-3' % code)
        p, t, i, j, o = load(code)
        quiz = [q for q in (o.get('quiz') or []) if isinstance(q, dict)]
        before = [q.get('answer') for q in quiz]
        before_txt = [q['options'][q['answer']] for q in quiz]
        for n, q in enumerate(quiz):
            opts = list(q.get('options') or [])
            if len(opts) != 4:
                continue
            a = q['answer']
            tgt = int(pat[n % 4])
            if a == tgt:
                continue
            opts[a], opts[tgt] = opts[tgt], opts[a]
            q['options'] = opts
            q['answer'] = tgt
        after = [q.get('answer') for q in quiz]
        after_txt = [q['options'][q['answer']] for q in quiz]
        if before_txt != after_txt:
            sys.exit('%s: correct answer text changed — refusing' % code)
        steps = {after[k + 1] - after[k] for k in range(len(after) - 1)}
        if len(steps) == 1 and len(after) >= 3:
            sys.exit('%s: still a fixed step %s' % (code, steps))
        open(p, 'w', encoding='utf-8').write(t[:i] + json.dumps(o, ensure_ascii=False) + t[j + 1:])
        print('%s: answers %s -> %s' % (code, before, after))
    return 0


if __name__ == '__main__':
    sys.exit(main(sys.argv))

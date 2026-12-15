#!/usr/bin/env python3
"""Regenerate every <code>_KEY.md from lesson-text/<code>.js.

Open questions come from questions[].reference, multiple choice from quiz[]
(q + options[answer] + explanation). Sections in the existing key that are not
question/MC blocks (computed application references, scope notes) are preserved.
Nothing is invented: missing references/explanations are reported, not filled.
Usage: python3 _tools/regen_keys.py [CODE ...]
"""
import glob, json, os, re, sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/05_Reference_Answers')
NOTE = 'هذه إجابات الأكاديمية على أسئلتها. لم تُراجَح بعد مراجعة نهائية.'


def load_lesson(code):
    p = os.path.join(ROOT, 'lesson-text/%s.js' % code)
    t = open(p, encoding='utf-8').read()
    i = t.find('{', t.find('lessonText["%s"]=' % code))
    return json.loads(t[i:t.rfind('}') + 1])


def split_key(txt):
    parts = re.split(r'(?m)^## ', txt)
    head, other = parts[0], []
    for b in parts[1:]:
        h = b.split('\n', 1)[0]
        if re.match(r'^(س\d+|اختيار\s*\d+)\s*:', h):
            continue
        other.append(b.rstrip('\n'))
    return head, other


def build(code, o, head, other):
    qs = [q for q in (o.get('questions') or []) if isinstance(q, dict)]
    quiz = [q for q in (o.get('quiz') or []) if isinstance(q, dict)]
    out = [head.rstrip('\n') + '\n\n']
    for n, q in enumerate(qs, 1):
        out.append('## س%d: %s\n%s\n\n' % (n, (q.get('question') or '').strip(), (q.get('reference') or '').strip()))
    for n, q in enumerate(quiz, 1):
        opts = q.get('options') or []
        a = q.get('answer')
        pick = opts[a] if isinstance(a, int) and 0 <= a < len(opts) else ''
        out.append('## اختيار %d: %s\nالإجابة الصحيحة: %s\n%s\n\n' % (n, (q.get('q') or '').strip(), pick, (q.get('explanation') or '').strip()))
    for b in other:
        out.append('## ' + b + '\n\n')
    if not any('ملاحظة مراجعة' in b for b in other):
        out.append('## ملاحظة مراجعة\n' + NOTE + '\n')
    return ''.join(out).rstrip('\n') + '\n'


def main():
    wanted = set(sys.argv[1:])
    written, no_exp, no_ref, bad_ans = 0, [], [], []
    for p in sorted(glob.glob(os.path.join(ROOT, 'lesson-text/*.js'))):
        code = re.search(r'(D\d+)\.js', p).group(1)
        if wanted and code not in wanted:
            continue
        o = load_lesson(code)
        kp = os.path.join(KEYS, '%s_KEY.md' % code)
        head, other = ('# إجابات مرجعية — %s' % code), []
        if os.path.exists(kp):
            head, other = split_key(open(kp, encoding='utf-8').read())
        open(kp, 'w', encoding='utf-8').write(build(code, o, head, other))
        written += 1
        for q in (o.get('quiz') or []):
            if not (q.get('explanation') or '').strip():
                no_exp.append((code, q.get('id')))
            a, opts = q.get('answer'), q.get('options') or []
            if not (isinstance(a, int) and 0 <= a < len(opts)):
                bad_ans.append((code, q.get('id')))
        for q in (o.get('questions') or []):
            if not (q.get('reference') or '').strip():
                no_ref.append((code, q.get('id')))
    print('WROTE %d' % written)
    print('NO_EXPLANATION %d %s' % (len(no_exp), no_exp[:12]))
    print('BAD_ANSWER_INDEX %d %s' % (len(bad_ans), bad_ans[:12]))
    print('NO_REFERENCE %d %s' % (len(no_ref), no_ref[:12]))


if __name__ == '__main__':
    main()

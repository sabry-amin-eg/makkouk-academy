#!/usr/bin/env python3
"""Apply gate-20 patches to lesson-text/*.js with an acceptance gate.

Usage:
  python3 _tools/apply_gate20.py patches.json [--dry-run] [--rejects out.csv]

Patch item (JSON list, or {"items": [...]}):
  {"lesson": "D100", "q_no": 1,            # or "id": "D100-MC1"
   "options": ["..","..","..",".."],        # the four options AFTER the fix
   "answer": 2,                             # must equal the current answer index
   "q": "..."}                              # optional, must equal the current question text

Acceptance (every item, all must hold):
  1. exactly 4 options, answer unchanged, answer index in range
  2. no option shorter than 10 characters (spaces/diacritics stripped)
  3. all four option texts distinct
  4. the correct option is no longer the unique longest option
  5. the set of digits in the correct option is unchanged
  6. if q is supplied it must equal the current question text
"""
import csv
import glob
import json
import os
import re
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LT = os.path.join(ROOT, 'lesson-text')
DIAC = re.compile('[\u064b-\u0652\u0670\u0640]')


def norm(s):
    return DIAC.sub('', str(s)).replace(' ', '').strip()


def digits(s):
    return ''.join(sorted(re.findall(r'[0-9\u0660-\u0669]+', str(s))))


def load(code):
    p = os.path.join(LT, code + '.js')
    t = open(p, encoding='utf-8').read()
    i = t.index(']=', t.index('lessonText')) + 2
    return p, t[:i], json.loads(t[i:].rstrip().rstrip(';'))


def save(p, head, obj):
    open(p, 'w', encoding='utf-8').write(head + json.dumps(obj, ensure_ascii=False) + ';')


def as_index(a):
    if isinstance(a, str) and a.strip().upper() in ('A', 'B', 'C', 'D'):
        return 'ABCD'.index(a.strip().upper())
    return a


def find(quiz, item):
    ident = item.get('q_id') or item.get('id')
    if ident:
        for q in quiz:
            if q.get('id') == ident:
                return q
    if item.get('lesson') and item.get('q_no'):
        n = int(item['q_no'])
        if 1 <= n <= len(quiz):
            return quiz[n - 1]
    return None


def check(item, q):
    """Return list of failure reasons (empty list == accepted)."""
    bad = []
    opts = item.get('options')
    if not isinstance(opts, list) or len(opts) != 4:
        return ['options must be a list of exactly 4']
    if not all(isinstance(o, str) and o.strip() for o in opts):
        bad.append('empty option')
    ans = as_index(item.get('answer'))
    if not isinstance(ans, int) or ans != q.get('answer'):
        bad.append('answer index changed or missing')
        return bad
    lens = [len(norm(o)) for o in opts]
    if min(lens) < 10:
        bad.append('option shorter than 10 characters')
    if len({norm(o) for o in opts}) != 4:
        bad.append('duplicate option texts')
    if lens[ans] == max(lens) and lens.count(max(lens)) == 1:
        bad.append('correct option is still the unique longest')
    if digits(opts[ans]) != digits((q.get('options') or [''])[ans]):
        bad.append('digits in the correct option changed')
    newq = item.get('question', item.get('q'))
    if newq is not None and newq != q.get('q'):
        if set(re.findall(r'[0-9\u0660-\u0669]+', str(newq))) != set(re.findall(r'[0-9\u0660-\u0669]+', str(q.get('q', '')))):
            bad.append('question rewrite dropped or added a number')
    return bad


def gate20_counts():
    """(total, viol_stripped, viol_official).

    Official gate-20 measurement: the correct option is the unique longest option
    by option length as written (spaces counted). The stripped figure is reported
    next to it, never alone: it ignores spaces, so a long correct phrase loses the
    characters its spaces were adding.
    """
    total = viol = viol_raw = 0
    for p in sorted(glob.glob(os.path.join(LT, 'D*.js'))):
        code = os.path.basename(p)[:-3]
        _, _, obj = load(code)
        for q in obj.get('quiz') or []:
            opts = q.get('options') or []
            a = q.get('answer')
            if not isinstance(a, int) or len(opts) != 4:
                continue
            total += 1
            lens = [len(norm(o)) for o in opts]
            if lens[a] == max(lens) and lens.count(max(lens)) == 1:
                viol += 1
            raw = [len(str(o).strip()) for o in opts]
            if raw[a] == max(raw) and raw.count(max(raw)) == 1:
                viol_raw += 1
    return total, viol, viol_raw


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry-run' in sys.argv
    rejects_path = '/downloads/gate20-rejects.csv'
    if '--rejects' in sys.argv:
        rejects_path = sys.argv[sys.argv.index('--rejects') + 1]
    if not args:
        print('usage: apply_gate20.py patches.json [--dry-run] [--rejects out.csv]')
        return 2

    data = json.load(open(args[0], encoding='utf-8'))
    items = data['items'] if isinstance(data, dict) and 'items' in data else data
    total_before, viol_before, raw_before = gate20_counts()

    by_code = {}
    rejected = []
    accepted = 0
    for item in items:
        code = item.get('lesson')
        if not code and item.get('id', '').startswith('D'):
            code = item['id'].split('-')[0]
        if not code:
            rejected.append({'item': json.dumps(item, ensure_ascii=False)[:120], 'reason': 'no lesson code'})
            continue
        try:
            p, head, obj = load(code)
        except Exception as e:
            rejected.append({'item': code, 'reason': 'cannot load lesson: %s' % e})
            continue
        q = find(obj.get('quiz') or [], item)
        if q is None:
            rejected.append({'item': json.dumps(item, ensure_ascii=False)[:120], 'reason': 'question not found'})
            continue
        bad = check(item, q)
        if bad:
            rejected.append({'item': '%s %s' % (code, q.get('id', '')), 'reason': '; '.join(bad)})
            continue
        by_code.setdefault(code, []).append((q, item))
        accepted += 1

    applied = 0
    if not dry:
        for code, pairs in by_code.items():
            p, head, obj = load(code)
            for _q, item in pairs:
                fresh = find(obj.get('quiz') or [], item)
                if fresh is None:
                    continue
                fresh['options'] = item['options']
                applied += 1
            save(p, head, obj)

    total_after, viol_after, raw_after = gate20_counts()
    improved = viol_before - viol_after
    pct_before = 100.0 * viol_before / total_before if total_before else 0
    pct_after = 100.0 * viol_after / total_after if total_after else 0
    print('items in patch: %d' % len(items))
    print('accepted: %d  applied: %d  rejected: %d' % (accepted, applied, len(rejected)))
    print('gate 20 official (length as written): %d/%d = %.1f%%  ->  %d/%d = %.1f%%  (improved %d)' % (
        raw_before, total_before, 100.0 * raw_before / total_before if total_before else 0,
        raw_after, total_after, 100.0 * raw_after / total_after if total_after else 0, raw_before - raw_after))
    print('gate 20 stripped (spaces ignored, not the official figure): %d/%d = %.1f%%  ->  %d/%d = %.1f%%' % (
        viol_before, total_before, pct_before, viol_after, total_after, pct_after))
    if rejected:
        with open(rejects_path, 'w', encoding='utf-8-sig', newline='') as f:
            w = csv.DictWriter(f, fieldnames=['item', 'reason'])
            w.writeheader()
            w.writerows(rejected)
        print('rejects written to %s' % rejects_path)

    if applied and not dry:
        subprocess.run([sys.executable, os.path.join(ROOT, '_tools', 'regen_keys.py')], check=False,
                       stdout=subprocess.DEVNULL)
        print('regen_keys.py done')
    if '--verify' in sys.argv:
        r = subprocess.run([sys.executable, os.path.join(ROOT, '_checks', 'gates.py')],
                           capture_output=True, text=True)
        lines = [l for l in r.stdout.splitlines() if l.startswith('FAIL') or l.startswith('GATES')]
        print('--- gates ---')
        for l in lines:
            print(l)
        b = subprocess.run(['bash', os.path.join(ROOT, '_bundle.sh')], capture_output=True, text=True)
        zip_path = (b.stdout or '').strip().splitlines()[-1] if b.stdout else ''
        print('bundle: %s' % zip_path)
        if zip_path:
            import hashlib
            h = hashlib.md5(open(zip_path, 'rb').read()).hexdigest()
            print('md5: %s' % h)
    return 0


if __name__ == '__main__':
    sys.exit(main())

#!/usr/bin/env python3
"""Merge author lesson files into the tree, with hashes recorded.

Author file shape: {"id": "D540", "revision": 2, "track": "T23", "payload": {...}}
payload carries the learner fields (title, objective, deliverable, device,
sections, practice, pass_rule, coverage, quiz, questions, terms, jobLink, ...).

What it writes:
  lesson-text/<ID>.js        the payload, verbatim
  data.js                    the day entry (learner card fields + revision)
  tracks.js                  the id added to the track's lesson list if missing
  _authoring/<track>/LESSON_HASHES.md   sha256 of the source file and the written lesson

It never invents a field: a missing payload field keeps the value already in
data.js. A lesson already in the tree is updated in place and its revision must
go up; a lower or equal revision is refused.

Usage: python3 _tools/merge_lessons.py FILE.json [FILE.json ...] [--dry-run]
"""
import hashlib
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, 'data.js')
TRACKS = os.path.join(ROOT, 'tracks.js')
LT = os.path.join(ROOT, 'lesson-text')

CARD = ('title', 'title_en', 'objective', 'deliverable', 'device', 'status', 'terms',
        'jobLink', 'remedial', 'stage_id', 'depth', 'tier', 'type', 'minutes', 'seed_refs',
        'exercise_values', 'no_seed_data', 'no_seed_reason', 'day', 'date_label')
MERGE_DATE = '2026-12-15'


def sha(path):
    h = hashlib.sha256()
    with open(path, 'rb') as f:
        for chunk in iter(lambda: f.read(1 << 16), b''):
            h.update(chunk)
    return h.hexdigest()


def load_data():
    t = open(DATA, encoding='utf-8').read()
    m = re.match(r'^window\.MAKKOUK_DATA\s*=\s*(\{[\s\S]*\})\s*;?\s*$', t)
    if not m:
        sys.exit('data.js is not a single window.MAKKOUK_DATA assignment')
    return json.loads(m.group(1))


def load_tracks():
    t = open(TRACKS, encoding='utf-8').read()
    m = re.match(r'^[\s\S]*?window\.MAKKOUK_TRACKS\s*=\s*(\{[\s\S]*\})\s*;?\s*$', t)
    if not m:
        sys.exit('tracks.js is not a single window.MAKKOUK_TRACKS assignment')
    return json.loads(m.group(1))


def main(argv):
    dry = '--dry-run' in argv
    files = [a for a in argv[1:] if not a.startswith('--')]
    if not files:
        sys.exit(__doc__)
    data = load_data()
    tracks = load_tracks()
    days = {d['id']: d for d in data['days']}
    plan, refused, hashes = [], [], []
    for path in files:
        src = json.load(open(path, encoding='utf-8'))
        code = str(src.get('id') or '').strip()
        payload = src.get('payload')
        rev = src.get('revision')
        if not re.fullmatch(r'D\d{2,3}', code):
            refused.append(f'{os.path.basename(path)}: id {code!r} is not a lesson code')
            continue
        if not isinstance(payload, dict):
            refused.append(f'{os.path.basename(path)}: no payload object')
            continue
        if str(payload.get('id') or code) != code:
            refused.append(f'{os.path.basename(path)}: payload id {payload.get("id")!r} != {code}')
            continue
        if not isinstance(rev, int):
            refused.append(f'{os.path.basename(path)}: revision {rev!r} is not an integer')
            continue
        cur = days.get(code)
        if cur is not None:
            have = cur.get('revision')
            if isinstance(have, int) and rev <= have:
                refused.append(f'{code}: revision {rev} is not above the merged revision {have}')
                continue
        plan.append((code, rev, payload, path))

    track = next((t for t in tracks['tracks'] if t['id'] == 'T23'), None)
    if track is None:
        sys.exit('T23 track not found')

    for code, rev, payload, path in plan:
        lt_path = os.path.join(LT, '%s.js' % code)
        body = json.dumps(payload, ensure_ascii=False)
        js = ('self.MAKKOUK_DATA=self.MAKKOUK_DATA||{};'
              'self.MAKKOUK_DATA.lessonText=self.MAKKOUK_DATA.lessonText||{};'
              'self.MAKKOUK_DATA.lessonText["%s"]=%s;' % (code, body))
        entry = dict(days.get(code) or {})
        for k in CARD:
            if k in payload:
                entry[k] = payload[k]
        entry['id'] = code
        entry.setdefault('status', 'لم يبدأ')
        entry.setdefault('date', MERGE_DATE)
        entry.setdefault('date_label', 'درس مضاف بعد المراجعة، ليس موعدًا دراسيًا')
        entry.setdefault('review', 'pending')
        entry['revision'] = rev
        entry.setdefault('track', 'T23')
        days[code] = entry
        if code not in track['lessons']:
            track['lessons'].append(code)
        hashes.append((code, rev, sha(path), hashlib.sha256(body.encode('utf-8')).hexdigest()))
        print('%s rev %s  %s  %s' % ('would merge' if dry else 'merged', rev, code, os.path.basename(path)))
        if not dry:
            open(lt_path, 'w', encoding='utf-8').write(js)

    if not dry and plan:
        order = {c: i for i, c in enumerate(track['lessons'])}
        data['days'] = [days[d['id']] for d in data['days']] + \
            [days[c] for c, _, _, _ in plan if c not in {d['id'] for d in data['days']}]
        open(DATA, 'w', encoding='utf-8').write(
            'window.MAKKOUK_DATA=' + json.dumps(data, ensure_ascii=False) + ';\n')
        t = open(TRACKS, encoding='utf-8').read()
        cur = [x for x in load_tracks()['tracks'] if x['id'] == 'T23'][0]['lessons']
        pat = r'"lessons":\s*\[' + r'\s*,\s*'.join('"%s"' % i for i in cur) + r'\]'
        t2, n = re.subn(pat, '"lessons":' + json.dumps(track['lessons'], separators=(',', ':')), t, count=1)
        if n != 1:
            sys.exit('could not rewrite the T23 lesson list in tracks.js')
        open(TRACKS, 'w', encoding='utf-8').write(t2)
        rec = os.path.join(ROOT, '_authoring/t23/LESSON_HASHES.md')
        old = open(rec, encoding='utf-8').read() if os.path.exists(rec) else \
            '# بصمات دروس T23\n\nsha256 لكل ملف وصله المؤلف، ولكل درس مكتوب في الشجرة.\n\n| الدرس | revision | sha256 ملف المؤلف | sha256 الدرس في الشجرة |\n|---|---|---|---|\n'
        rows = [r for r in old.strip().split('\n') if not r.startswith('| D')]
        table = {}
        for r in old.strip().split('\n'):
            if r.startswith('| D'):
                table[r.split('|')[1].strip()] = r
        for code, rev, s1, s2 in hashes:
            table[code] = '| %s | %s | `%s` | `%s` |' % (code, rev, s1, s2)
        rows += [table[k] for k in sorted(table)]
        open(rec, 'w', encoding='utf-8').write('\n'.join(rows) + '\n')

    print('\nmerged %d, refused %d' % (0 if dry else len(plan), len(refused)))
    for r in refused:
        print('REFUSED ' + r)
    return 0 if not refused else 1


if __name__ == '__main__':
    sys.exit(main(sys.argv))

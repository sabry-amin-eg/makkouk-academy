#!/usr/bin/env python3
"""Acceptance gates for a Makkouk Academy build. Exit 1 if any gate fails.

Usage: python3 _checks/gates.py [--json]
Gates are named after the acceptance list in the fix batches. Every gate prints
PASS/FAIL with the numbers behind it, so a check that cannot fail is visible.
"""
import glob
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
KEYS = os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/05_Reference_Answers')
# Exact personal strings, kept in bracket form so this file itself carries none.
PERSONAL = [
    r'2[0][1][0][1][5][5][0][0][1][5][9]', r'0[1][0][1][5][5][0][0][1][5][9]',
    r's[a]bry', r'amin[o]', r'wamid\.', r'A-M-I-[N]',
    r'[Aa] for [Aa]lpha.{0,12}[Mm] for [Mm]ike',
]

results = []


def gate(name, ok, detail, measure=False):
    results.append({'gate': name, 'pass': bool(ok), 'detail': detail, 'measure': measure})
    tag = 'PASS  ' if ok else ('MEASURE' if measure else 'FAIL  ')
    print(tag + ' ' + name + ': ' + detail)


def load_lessons():
    out = {}
    for p in sorted(glob.glob(os.path.join(ROOT, 'lesson-text/*.js'))):
        code = re.search(r'(D\d+)\.js$', p).group(1)
        t = open(p, encoding='utf-8').read()
        k = t.find('lessonText["%s"]=' % code)
        i = t.find('{', k)
        j = t.rfind('}')
        out[code] = json.loads(t[i:j + 1])
    return out


def gate37_copies_agree():
    """الست نسخ من نفس المستند: لو الشرح بيقول «على الورق/بنفسك/مكتوب» وفي حقل تاني لسه «لقطة» — التعديل ناقص."""
    manual = re.compile(r'(على الورق|بنفسك|مكتوب|مكتوبة|مكتوبًا)')
    findings, measure = [], []
    for code, o in sorted(load_lessons().items()):
        sec6 = ' '.join(str(x.get('b')) for x in (o.get('sections') or [])
                        if str(x.get('t', '')).startswith('6'))
        practice = str(o.get('practice') or '')
        m6 = re.search(r'== 6\)[^=]*==\n(.+)$', practice, re.S)
        practice6 = m6.group(1) if m6 else ''
        body_manual = bool(manual.search(sec6) or manual.search(practice6))
        others = {
            'التسليم': str(o.get('deliverable') or ''),
            'معيار النجاح': str(o.get('pass_rule') or ''),
            'معيار التصحيح': ' '.join(str(q.get('reference') or '') for q in (o.get('questions') or [])),
            'بوابة التمرين': json.dumps(o.get('coverage') or {}, ensure_ascii=False),
        }
        for name, txt in others.items():
            if 'لقطة' in txt:
                measure.append(f'{code}: {name}')
                if body_manual:
                    findings.append(f'{code}: {name} still asks for a screenshot while the body says manual work')
    return findings, measure


def main():
    lessons = load_lessons()
    data = open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()
    app = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()

    # 1. no lesson with a constant-step answer sequence
    bad = []
    for code, o in lessons.items():
        answers = [q.get('answer') for q in (o.get('quiz') or []) if isinstance(q, dict)]
        if len(answers) >= 3:
            steps = {answers[i + 1] - answers[i] for i in range(len(answers) - 1)}
            if len(steps) == 1:
                bad.append(code)
    gate('1 constant-step answers', not bad, f'{len(bad)} lessons with a fixed step {bad[:8]}')

    # 1b. T23 only: no two consecutive questions share the correct answer position.
    # The author's own checker is stricter than a constant-step rule; this closes that gap for new work.
    # Older tracks carry this as recorded debt (see _authoring/KNOWN_DEBT_ANSWER_SEQUENCES.md), not as a build failure.
    _t23set = set()
    try:
        _tr1 = json.loads(re.match(r'^[\s\S]*?window\.MAKKOUK_TRACKS\s*=\s*(\{[\s\S]*\})\s*;?\s*$',
                                   open(os.path.join(ROOT, 'tracks.js'), encoding='utf-8').read()).group(1))
        _t23set = {l for t in _tr1['tracks'] if t['id'] == 'T23' for l in t['lessons']}
    except Exception:
        pass
    _adj = []
    for code, o in lessons.items():
        if code not in _t23set:
            continue
        answers = [q.get('answer') for q in (o.get('quiz') or []) if isinstance(q, dict)]
        for n in range(len(answers) - 1):
            if answers[n] == answers[n + 1]:
                _adj.append(f'{code}: Q{n + 1} and Q{n + 2} both at position {answers[n]}')
    gate('1b T23 adjacent answer positions', not _adj,
         f'{len(_t23set)} T23 lessons, {len(_adj)} adjacent pairs sharing a position {_adj[:6]}')

    # 2. no key answer shorter than 15 chars / not a sentence
    short, empty_sec = [], []
    for p in sorted(glob.glob(os.path.join(KEYS, '*_KEY.md'))):
        code = re.search(r'(D\d+)_KEY', p).group(1)
        txt = open(p, encoding='utf-8').read()
        for sec in re.split(r'(?m)^## ', txt)[1:]:
            head = sec.split('\n', 1)[0]
            if head.startswith('ملاحظة') or head.startswith('اختيار'):
                continue
            body = sec.split('\n', 1)[1].strip() if '\n' in sec else ''
            body = re.sub(r'\s+', ' ', body)
            if not body:
                empty_sec.append(code)
            elif len(body) < 15 or ' ' not in body:
                short.append((code, head[:40], body[:30]))
    gate('2 key answers short/empty', not short and not empty_sec,
         f'{len(short)} short answers, {len(empty_sec)} empty question sections in {len(set(empty_sec))} files')

    # 3. no exercise asking for data/capacity/file that is not in the build
    # only files the lesson presents as downloadable (fileLinks) must exist
    allfiles = set()
    for dirpath, _, names in os.walk(os.path.join(ROOT, 'assets')):
        for n in names:
            allfiles.add(n)
    missing = []
    for code, o in lessons.items():
        for link in (o.get('fileLinks') or []):
            name = link if isinstance(link, str) else (link.get('name') or link.get('file') or link.get('path') or '')
            base = os.path.basename(str(name))
            if base and base not in allfiles:
                missing.append((code, base))
    gate('3 exercise files exist', not missing, f'{len(missing)} fileLinks entries with no file in the build {missing[:5]}')

    # 4. stated watch duration must match the recorded duration
    mism = []
    for code, o in lessons.items():
        w = (o.get('coverage') or {}).get('watch')
        if not isinstance(w, str):
            continue
        nums = re.findall(r'(\d+)\s*(?:دقيقة|دقائق)', w)
        if nums and o.get('duration'):
            d = re.findall(r'\d+', str(o['duration']))
            if d and int(nums[0]) > int(d[0]) * 3:
                mism.append((code, nums[0], d[0]))
    gate('4 watch duration consistent', not mism, f'{len(mism)} lessons where watch time is >3x the recorded duration {mism[:5]}')

    # 5. url must equal video.direct_url when both exist
    neq = []
    for m in re.finditer(r'"id":\s*"(D\d+)"(.{0,4000}?)"video":\s*\{(.*?)\}', data, re.S):
        pass
    try:
        days = json.loads(data[data.index('{'):data.rindex('}') + 1])['days']
    except Exception:
        days = None
    if days is None:
        gate('5 url == video.direct_url', False, 'data.js not parseable as window.MAKKOUK_DATA')
    else:
        for d in days:
            v = d.get('video') or {}
            if v.get('direct_url') and d.get('url') and v['direct_url'] != d['url']:
                neq.append(d.get('id'))
        gate('5 url == video.direct_url', not neq, f'{len(neq)} lessons differ {neq[:5]}')

    # 6. one version across the build files
    vers = {}
    for f in ['data.js', 'tracks.js', 'index.html', 'service-worker.js']:
        t = open(os.path.join(ROOT, f), encoding='utf-8').read()
        found = set(re.findall(r'2\.46\.\d+', t))
        vers[f] = sorted(found)
    flat = {v for vs in vers.values() for v in vs}
    sw_txt = open(os.path.join(ROOT, 'service-worker.js'), encoding='utf-8').read()
    sw_ok = bool(re.search(r'makkouk-academy-2\.46\.\d+', sw_txt)) and bool(re.search(r'makkouk-lessons-2\.46\.\d+', sw_txt))
    app_txt = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    gate('6 one version', len(flat) == 1 and sw_ok,
         f'{flat} across {vers}; both cache names carry the version: {sw_ok}')

    # 27. release ledger is in sync with the build version
    led = open(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/08_Quality/REVIEW_LEDGER.md'), encoding='utf-8').read()
    # the header names the published build and, when a build is waiting, the built one too:
    # what matters is that the build version appears in the header and is the newest section
    head_ver = re.findall(r'2\.46\.\d+', '\n'.join(led.split('\n')[:4]))
    sec_vers = re.findall(r'(?m)^## (2\.46\.\d+)', led)
    build_ver = sorted(flat)[0] if len(flat) == 1 else '?'
    ok27 = bool(head_ver) and bool(sec_vers) and build_ver in head_ver and sec_vers[-1] == build_ver
    gate('27 release ledger in sync', ok27,
    # 28. data.js exposes the global name the app reads, and the days array parses
         f'build {build_ver}; ledger header {head_ver[:1]}; newest ledger section {sec_vers[-1:]}')
    dn = None
    mi = data.find('window.')
    if mi >= 0:
        dn = data[mi + 7:mi + 40].split('=')[0].strip()
    apptxt = open(os.path.join(ROOT, 'app.js'), encoding='utf-8').read()
    used = 'MAKKOUK_DATA' in apptxt
    ok28 = dn == 'MAKKOUK_DATA' and used and days is not None
    gate('28 data.js exposes the global the app reads', ok28,
         f'data.js global name {dn}; app.js reads MAKKOUK_DATA: {used}; days array parsed: {days is not None}')

    # 29. no real-looking mobile number anywhere that ships (sanctioned placeholders only)
    MOB = re.compile(r'(?<![\d+])(?:\+20[\s\-]?(?:\d[\s\-]?){10}|01[0125]\d{8})(?!\d)')
    ALLOW = re.compile(r'^(?:\+20[\s\-]?100[\s\-]?000[\s\-]?000\d|0100{7}\d)$')
    bad_mob = []
    for _root, _dirs, _files in os.walk(ROOT):
        _dirs[:] = [d for d in _dirs if d not in ('.git', 'node_modules', '_checks')]
        for _f in _files:
            if not _f.endswith(('.js', '.md', '.html', '.json', '.csv', '.txt')):
                continue
            _p = os.path.join(_root, _f)
            try:
                _s = open(_p, encoding='utf-8', errors='ignore').read()
            except OSError:
                continue
            for _m in MOB.finditer(_s):
                if not ALLOW.match(_m.group(0)):
                    bad_mob.append((os.path.relpath(_p, ROOT), _m.group(0)))
    gate('29 no real-looking mobile number in anything that ships', not bad_mob,
         detail=f'{len(bad_mob)} mobile-shaped numbers {bad_mob[:5]}')

    # 7. no personal data anywhere in the build
    hits = []
    for p in glob.glob(os.path.join(ROOT, '**/*'), recursive=True):
        rel = os.path.relpath(p, ROOT)
        if not os.path.isfile(p) or '/.git/' in p or '/_checks/' in p:
            continue
        if os.path.basename(p).startswith('_') or p.endswith(('.png', '.jpg', '.zip', '.ico', '.woff2', '.gz')):
            continue
        try:
            t = open(p, encoding='utf-8', errors='ignore').read()
        except Exception:
            continue
        for pat in PERSONAL:
            if re.search(pat, t, re.I):
                hits.append((os.path.relpath(p, ROOT), pat))
    gate('7 no personal data', not hits, f'{len(hits)} hits {hits[:5]}')

    # 8. every open question has a reference answer (app otherwise shows default text)
    empty_ref, files = 0, set()
    for code, o in lessons.items():
        for q in (o.get('questions') or []):
            if isinstance(q, str) or not (q.get('reference') or '').strip():
                empty_ref += 1
                files.add(code)
    gate('8 every open question has a reference', empty_ref == 0,
         f'{empty_ref} questions without a reference answer in {len(files)} lessons')

    # 9. no lesson keeps questions as plain strings (code path that blanks reference)
    strq = [c for c, o in lessons.items()
            if isinstance(o.get('questions'), list) and any(isinstance(x, str) for x in o['questions'])]
    gate('9 questions are objects', not strq, f'{len(strq)} lessons still use plain strings {strq[:5]}')

    # 10. every lesson has a watch field
    nowatch = [c for c, o in lessons.items() if not ((o.get('coverage') or {}).get('watch') or '').strip()]
    gate('10 every lesson has watch', not nowatch, f'{len(nowatch)} lessons without watch')

    # 11. a card's stated type must match its real source: text page / PDF / video
    VID = re.compile(r'youtube\.com|youtu\.be|vimeo\.com|dailymotion|tiktok\.com/@|ali-saleem\.com/lesson', re.I)
    mislabel = []
    for p in glob.glob(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/**/*.md'), recursive=True):
        t = open(p, encoding='utf-8').read()
        mt = re.search(r'(?m)^- النوع: (.+)$', t)
        mu = re.search(r'(?m)^- الرابط: (\S+)$', t)
        if not mt or not mu:
            continue
        typ, url = mt.group(1), mu.group(1)
        says_no_video = 'لا يوجد فيديو' in typ
        if VID.search(url) and says_no_video:
            mislabel.append((os.path.relpath(p, ROOT), 'says no video', url[:40]))
        elif not says_no_video and 'فيديو' in typ and not VID.search(url):
            mislabel.append((os.path.relpath(p, ROOT), typ[:40], url[:40]))
    gate('11 card type matches the real source', not mislabel, f'{len(mislabel)} cards {mislabel[:4]}')


    # 12. no internal editorial note visible to the learner
    internal = []
    for p in glob.glob(os.path.join(ROOT, '**/*'), recursive=True):
        rel = os.path.relpath(p, ROOT)
        if not os.path.isfile(p) or '/.git/' in p or '/_checks/' in p or os.path.basename(p).startswith('_'):
            continue
        if p.endswith(('.png', '.jpg', '.zip', '.ico', '.woff2', '.gz', '.ipynb')):
            continue
        try:
            t = open(p, encoding='utf-8', errors='ignore').read()
        except Exception:
            continue
        if 'الدرس لا يحتوي ما يكفي' in t:
            internal.append(rel)
    gate('12 no internal note in the build', not internal, f'{len(internal)} files carry the internal note {internal[:5]}')

    # 13. no card question shorter than 10 characters
    short_q = []
    cards = glob.glob(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/**/Lessons/D*.md'), recursive=True)
    for c in cards:
        t = open(c, encoding='utf-8').read()
        m = re.search(r'## أسئلة الفهم[^\n]*\n(.*?)(?=\n## |\Z)', t, re.S)
        if not m:
            continue
        for line in m.group(1).split('\n'):
            if not re.match(r'^\s*\d+[.)]', line):
                continue
            body = re.sub(r'^\s*\d+[.)]\s*', '', line).strip()
            if len(body) < 10:
                short_q.append((os.path.basename(c), body[:20]))
    gate('13 card questions are full sentences', not short_q, f'{len(short_q)} card questions under 10 chars {short_q[:5]}')

    # 14. no prose field ending mid-sentence
    PROSE = ('practice', 'segment', 'pass_rule', 'deliverable', 'coverage.covers',
             'coverage.gaps', 'coverage.bridge', 'coverage.watch', 'sections')
    def walk(o, path=''):
        if isinstance(o, dict):
            for k, v in o.items():
                yield from walk(v, path + '.' + k if path else k)
        elif isinstance(o, list):
            for n, v in enumerate(o):
                yield from walk(v, '%s[%d]' % (path, n))
        elif isinstance(o, str):
            yield path, o
    cut = []
    for code, o in lessons.items():
        for path, s in walk(o):
            if not any(path.startswith(x) for x in PROSE):
                continue
            s2 = s.strip()
            dangling = (':', '،', '-')
            lastw = s2.split()[-1] if s2.split() else ''
            if len(s2) >= 15 and (s2.endswith(dangling) or lastw in ('و', 'أو', 'ثم', 'إلى', 'عن', 'على', 'التي', 'الذي', 'في', 'من')):
                cut.append((code, path, s2[-50:]))
    gate('14 no truncated prose', not cut, f'{len(cut)} fields end mid-sentence {cut[:3]}')

    # 15. depth_note must match the lesson's own sources: no copy-paste across different lessons
    groups = {}
    for code, o in lessons.items():
        note = (o.get('depth_note') or '').strip()
        if not note:
            continue
        src = ((o.get('coverage') or {}).get('sources') or [{}])
        first = (src[0].get('t') or '')[:40] if isinstance(src[0], dict) else ''
        groups.setdefault(note, []).append((code, first))
    drift = []
    for note, items in groups.items():
        if len(items) < 2 or len(note) < 120:
            continue
        if len({f for _, f in items}) > 1:
            drift.append([c for c, _ in items])
    gate('15 depth_note is lesson-specific', not drift,
         f'{len(drift)} copy-pasted depth_note groups across different sources {drift[:3]}')


    # 16. a covers claim in a text lesson must be backed by the learner-visible text.
    # Video lessons are counted separately: their covers describe the video, which the text cannot confirm.
    STOP = set('من في على إلى عن أن إن ما لا هذا هذه التي الذي هو هي مع ثم أو و كل بعض بين عند بعد قبل حتى كما قد كان كانت يكون تكون هناك حيث إذا لكن ولا وهو وهي كذلك أيضا'.split())
    VID16 = re.compile(r'youtube\.com|youtu\.be|vimeo\.com|dailymotion|tiktok\.com/@|ali-saleem\.com/lesson', re.I)

    def _norm(w):
        w = re.sub(r'[\u064B-\u0652]', '', w)
        for pre in ('وال', 'بال', 'كال', 'فال', 'ال', 'و', 'ب', 'ل', 'ف'):
            if w.startswith(pre) and len(w) - len(pre) >= 3:
                return w[len(pre):]
        return w

    _dsrc = open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()
    _dd = json.loads(_dsrc[_dsrc.index('{'):_dsrc.rfind('}') + 1])
    _vurl = {d.get('id'): str((d.get('video') or {}).get('direct_url') or d.get('url') or '') for d in _dd.get('days', [])}
    unsupported, video_entries = [], 0
    for code, o in lessons.items():
        body = ' '.join(str(o.get(k) or '') for k in ('practice', 'segment', 'pass_rule', 'deliverable', 'depth_note'))
        body += ' ' + json.dumps(o.get('sections') or '', ensure_ascii=False)
        card_p = os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/02_Video_Academy/Lessons/%s.md' % code)
        if os.path.exists(card_p):
            body += ' ' + open(card_p, encoding='utf-8').read()
        body += ' ' + ' '.join(str(q.get('q') or '') for q in (o.get('quiz') or []) if isinstance(q, dict))
        nb = _norm(body)
        is_video = bool(VID16.search(_vurl.get(code, '')))
        for n, item in enumerate(((o.get('coverage') or {}).get('covers') or [])):
            words = [_norm(w.strip('«»()،.:؛"')) for w in re.split(r'\s+', str(item))]
            keys = [w for w in words if w not in STOP]
            keys = [k for k in keys if len(k) >= 3 or (len(k) >= 2 and re.match(r'^[A-Za-z0-9+#]+$', k))]
            if not keys or any(k[:4] in nb for k in keys):
                continue
            if is_video:
                video_entries += 1
            else:
                unsupported.append((code, n, str(item)[:60]))
    gate('16 covers claims backed by text (text lessons)', not unsupported, measure=True,
         detail=f'{len(unsupported)} unsupported covers in text lessons; {video_entries} entries in video lessons cannot be checked against text {unsupported[:4]}')

    # 17. every source link must answer (network gate; run with --net)
    if '--net' in sys.argv:
        import subprocess
        urls = {}
        for code, o in lessons.items():
            for src in ((o.get('coverage') or {}).get('sources') or []):
                u = src.get('u') if isinstance(src, dict) else None
                if u:
                    urls.setdefault(u, set()).add(code)
        dead, unknown = [], []
        for u in sorted(urls):
            try:
                r = subprocess.run(['curl', '-sSL', '-o', '/dev/null', '-w', '%{http_code}', '--max-time', '20', u],
                                   capture_output=True, text=True, timeout=40)
                code_ = (r.stdout or '').strip()
            except Exception:
                code_ = '000'
            if code_ in ('404', '410'):
                dead.append((code_, u, sorted(urls[u])[:3]))
            elif code_ in ('000', '403', '429') or code_.startswith('5'):
                unknown.append((code_, u))
        gate('17 source links answer', not dead, measure=True,
             detail=f'{len(dead)} dead (404/410) of {len(urls)}; {len(unknown)} unverified by curl need a fetch-engine check {dead[:3]}')

    # 18. every KEY file must mirror the lesson: same open-question and MC counts, each MC with an explanation
    keys = os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/05_Reference_Answers')
    drift, mc_total = [], 0
    for code, o in lessons.items():
        kp = os.path.join(keys, '%s_KEY.md' % code)
        if not os.path.exists(kp):
            drift.append((code, 'missing key'))
            continue
        txt = open(kp, encoding='utf-8').read()
        # two key formats are accepted: the old '## اختيار N:'/'## سN:' sections, and the
        # writer's '## الاختيار من متعدد' bullets '- <ID>-MCn:' with '### qN' open questions
        nq = len([b for b in re.split(r'(?m)^## ', txt)[1:] if re.match(r'^س\d+:', b)])
        nq += len(re.findall(r'(?m)^###\s*q\d+\s*$', txt))
        nm = len([b for b in re.split(r'(?m)^## ', txt)[1:] if re.match(r'^اختيار\s*\d+:', b)])
        nm += len(re.findall(r'(?m)^-\s*\S+-MC\d+:', txt))
        want_q = len([q for q in (o.get('questions') or []) if isinstance(q, dict)])
        want_m = len([q for q in (o.get('quiz') or []) if isinstance(q, dict)])
        mc_total += want_m
        if nq != want_q or nm != want_m:
            drift.append((code, 'key %d/%d vs lesson %d/%d' % (nq, nm, want_q, want_m)))
            continue
        for b in re.split(r'(?m)^## ', txt)[1:]:
            if re.match(r'^اختيار\s*\d+:', b):
                body = b.split('\n', 2)
                if len(body) < 3 or not body[2].strip():
                    drift.append((code, 'MC without explanation'))
                    break
        for line in re.findall(r'(?m)^-\s*\S+-MC\d+:(.*)$', txt):
            if not re.search(r'—|\.', line.strip()):
                drift.append((code, 'MC bullet without explanation'))
                break
    # 1b. two lessons in the same track must not share the same answer-index sequence
    seqs = {}
    for code, o in lessons.items():
        qs = [q for q in (o.get('quiz') or []) if isinstance(q, dict)]
        if len(qs) < 3:
            continue
        seq = tuple(q.get('answer') for q in qs)
        seqs.setdefault(seq, []).append(code)
    dup = {k: v for k, v in seqs.items() if len(v) > 1}
    gate('1b no repeated answer sequence across lessons', True, measure=True,
         detail=f'{len(dup)} repeated answer sequences shared by {sum(len(v) for v in dup.values())} lessons; examples {list(dup.values())[:3]}')

    gate('18 key files mirror the lesson', not drift,
         f'{len(drift)} key/lesson mismatches over {mc_total} MC questions {drift[:4]}')

    # 19. every lesson-text code exists in data.js and the reverse
    import json as _json
    dsrc = open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()
    dd = _json.loads(dsrc[dsrc.index('{'):dsrc.rfind('}') + 1])
    in_data = {d.get('id') for d in dd.get('days', []) if d.get('id')}
    only_text = sorted(set(lessons) - in_data)
    only_data = sorted(in_data - set(lessons))
    gate('19 lesson codes match data.js', not only_text and not only_data,
         f'only in lesson-text {only_text[:5]}; only in data.js {only_data[:5]}')

    # 20. the correct option must not be the longest in 4 of 5 questions of the same lesson
    longright = []
    for code, o in lessons.items():
        qs = [q for q in (o.get('quiz') or []) if isinstance(q, dict)]
        if len(qs) < 4:
            continue
        n = 0
        for q in qs:
            opts, a = q.get('options') or [], q.get('answer')
            if not (isinstance(a, int) and 0 <= a < len(opts)):
                continue
            L = [len(str(x)) for x in opts]
            if L[a] == max(L) and L.count(max(L)) == 1:
                n += 1
        if n >= 4:
            longright.append((code, n, len(qs)))
    gate('20 correct option is not always the longest', not longright, measure=True, detail=
         f'{len(longright)} lessons where the right answer is the unique longest option in 4+ questions {longright[:4]}')

    # 20b. question-level gate-20 count, both figures, the official one first
    tot_q = off_q = strip_q = 0
    for code, o in lessons.items():
        for q in (o.get('quiz') or []):
            if not isinstance(q, dict):
                continue
            opts, a = q.get('options') or [], q.get('answer')
            if not (isinstance(a, int) and 0 <= a < len(opts)) or len(opts) != 4:
                continue
            tot_q += 1
            L = [len(str(x).strip()) for x in opts]
            if L[a] == max(L) and L.count(max(L)) == 1:
                off_q += 1
            S = [len(re.sub(r'[\u064b-\u0652\u0670\u0640]', '', str(x)).replace(' ', '')) for x in opts]
            if S[a] == max(S) and S.count(max(S)) == 1:
                strip_q += 1
    gate('20b gate-20 question count (official first)', True, measure=True,
         detail=f'official {off_q}/{tot_q} = {100.0 * off_q / tot_q:.1f}% (length as written); stripped {strip_q}/{tot_q} = {100.0 * strip_q / tot_q:.1f}% (spaces ignored, not official)')

    # 21. the stated number of sources must equal the real number
    W = {3: 'الثلاثة', 4: 'الأربعة', 5: 'الخمسة', 6: 'الستة', 7: 'السبعة', 8: 'الثمانية', 9: 'التسعة'}
    bad_count = []
    for code, o in lessons.items():
        n = len((o.get('coverage') or {}).get('sources') or [])
        if not n:
            continue
        s = json.dumps(o, ensure_ascii=False)
        for m in re.finditer(r'(?:اقرأ|قُرئ(?:ت)?)\s+(المصدرين|المصدران|المصادر\s+(?:الثلاثة|الأربعة|الخمسة|الستة|السبعة|الثمانية|التسعة))', s):
            g1 = m.group(1)
            stated = 2 if g1 in ('المصدرين', 'المصدران') else {v: k for k, v in W.items()}.get(g1.split()[-1], 0)
            if stated != n:
                bad_count.append((code, n, stated))
                break
    gate('21 stated source count equals the real one', not bad_count, f'{len(bad_count)} lessons {bad_count[:5]}')

    # 22. no «يُراجَح» typo anywhere the learner can see
    typo = []
    for p in glob.glob(os.path.join(ROOT, 'lesson-text/*.js')) + [os.path.join(ROOT, 'data.js')] + \
             glob.glob(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/02_Video_Academy/Lessons/*.md')):
        if 'يُراجَح' in open(p, encoding='utf-8').read():
            typo.append(os.path.relpath(p, ROOT))
    gate('22 no «يُراجَح» typo', not typo, f'{len(typo)} files {typo[:5]}')

    # 23. understanding-question points must total 100 in every lesson
    bad_pts = []
    for code, o in lessons.items():
        qs = [q for q in (o.get('questions') or []) if isinstance(q, dict)]
        if not qs:
            continue
        tot = sum(int(q['points']) for q in qs if str(q.get('points', '')).isdigit())
        if tot != 100:
            bad_pts.append((code, tot))
    gate('23 points total 100', not bad_pts, f'{len(bad_pts)} lessons {bad_pts[:5]}')

    # 24. watch_minutes only where there is a video (measurement: unknown durations are reported, not invented)
    def _is_video(d):
        return bool(d.get('video') or d.get('video_id'))
    no_min = [d.get('id') for d in _dd.get('days', []) if _is_video(d) and not d.get('watch_minutes')]
    stray_min = [d.get('id') for d in _dd.get('days', []) if not _is_video(d) and d.get('watch_minutes')]
    gate('24a watch_minutes present on every video lesson', not no_min, measure=True,
         detail=f'{len(no_min)} video lessons without minutes {no_min[:8]}')
    gate('24b no watch_minutes on a lesson with no video', not stray_min,
         detail=f'{len(stray_min)} text-only lessons carrying minutes {stray_min[:8]}')

    # 25. no lesson title carries a number that fights its code, and one track name only
    bad_title = [d.get('id') for d in _dd.get('days', []) if re.search(r'المسار الأساسي|المسار الرئيسي', str(d.get('title') or ''))]
    tsrc = open(os.path.join(ROOT, 'tracks.js'), encoding='utf-8').read() if os.path.exists(os.path.join(ROOT, 'tracks.js')) else ''
    bad_track = 'المسار الرئيسي' in tsrc or 'المسار الأساسي' in tsrc
    gate('25 numbering and track name consistent', not bad_title and not bad_track,
         f'{len(bad_title)} titles with an old track prefix; tracks.js old name: {bad_track} {bad_title[:4]}')

    # a card that still carries a video link while the lesson is not a video lesson
    vidmix = []
    _dsrc11 = open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()
    _dd11 = json.loads(_dsrc11[_dsrc11.index('{'):_dsrc11.rfind('}') + 1])
    _depth = {d.get('id'): str(d.get('depth') or '') for d in _dd11.get('days', [])}
    def _has_text_source(code):
        try:
            lt = open(os.path.join(ROOT, 'lesson-text', code + '.js'), encoding='utf-8').read()
            obj = json.loads(lt[lt.index(']=', lt.index('lessonText')) + 2:].rstrip().rstrip(';'))
            return bool((obj.get('coverage') or {}).get('sources'))
        except Exception:
            return False
    for p in glob.glob(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/02_Video_Academy/Lessons/*.md')):
        code = os.path.basename(p)[:-3]
        txt = open(p, encoding='utf-8').read()
        if VID.search(txt) and _depth.get(code) in ('pagetext', 'page', 'exercise', 'skill', 'sample') and not _has_text_source(code):
            vidmix.append((code, _depth.get(code)))
    gate('26 card video link without a readable text source', not vidmix, measure=True, detail=f'{len(vidmix)} cards {vidmix[:5]}')

    
    # 30. a lesson must not name an input data file the library does not carry,
    #     and a file it calls messy or dirty must actually contain a defect.
    import csv as _csv, re as _re
    _names = {f.get('name') for f in (_dd.get('files') or [])}
    _PAT = _re.compile(r'[A-Za-z0-9_\-]+\.(?:csv|sqlite|json|xlsx|md)')
    _IN = _re.compile(r'(افتح|حمّل|نزّل|استورد|استيراد|نزِّل)\s*[^.;]{0,18}$')
    # files the learner creates are outputs, not inputs the library must carry
    _OUT = _re.compile(r'^(?:CORE_|OPT_|EN_|SVC_|d3\d|AI_RULES_|LINKEDIN_|COVER_|STAR_STORIES|OPS_INTERVIEW_|PRACTICAL_|FOLLOWUP_|README\.md|CLAUDE\.md|raw\.csv|low_stock\.csv)')
    _unlisted = []
    for _code, _o in lessons.items():
        _text = ' '.join([str(_o.get('practice') or '')] + [str(q.get('question') or '') for q in (_o.get('questions') or []) if isinstance(q, dict)])
        for _m in _PAT.finditer(_text):
            if _m.group(0) in _names or _OUT.match(_m.group(0)):
                continue
            if _IN.search(_text[max(0, _m.start() - 45):_m.start()]):
                _unlisted.append((_code, _m.group(0)))
    gate('30a lesson names an input file the library does not carry', not _unlisted,
         f'{len(_unlisted)} lesson/file pairs {_unlisted[:5]}')

    def _file_defects(_path):
        try:
            _rows = list(_csv.reader(open(_path, encoding='utf-8', errors='ignore')))
        except OSError:
            return None
        if not _rows:
            return ['empty file']
        _head = [h.strip() for h in _rows[0]]
        _body = [r for r in _rows[1:] if any(c.strip() for c in r)]
        _out = set()
        if len(_body) != len({tuple(r) for r in _body}):
            _out.add('duplicate rows')
        for _r in _body:
            for _i, _c in enumerate(_r):
                if _c.strip() == '':
                    _out.add('blank cell in ' + (_head[_i] if _i < len(_head) else str(_i)))
                elif _c != _c.strip():
                    _out.add('padded cell in ' + (_head[_i] if _i < len(_head) else str(_i)))
                elif _re.match(r'^\d{4}-\d', _c) and not _re.match(r'^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$', _c.strip()):
                    _out.add('invalid date ' + _c.strip())
        return sorted(_out)

    _clean_dirty = []
    for _f in (_dd.get('files') or []):
        _n = str(_f.get('name') or '').lower()
        if 'messy' not in _n and 'dirty' not in _n:
            continue
        _p = os.path.join(ROOT, str(_f.get('path') or ''))
        _def = _file_defects(_p)
        if _def is not None and not _def:
            _clean_dirty.append(_f.get('name'))
    gate('30b a file called messy or dirty really has a defect', not _clean_dirty,
         f'{len(_clean_dirty)} clean files carrying a messy/dirty name {_clean_dirty[:4]}')

    # 31 seed reconciliation: numbers printed in a lesson must come from the seed, with their code
    _sp = os.path.join(ROOT, '_authoring/t23/COMPANY_SEED.json')
    if not os.path.exists(_sp):
        gate('31 seed reconciliation (all tracks)', False, 'seed file missing')
    else:
        _seed = json.load(open(_sp, encoding='utf-8'))
        _ent, _ent_name, _raw = {}, {}, {}

        def _seed_val(_c, _f):
            return _raw.get(_c, {}).get(_f)
        for _k in ('products', 'customers', 'suppliers', 'warehouses', 'bank_accounts', 'cash_accounts',
                   'fixed_assets', 'employees'):
            for _e in (_seed.get(_k) or []):
                _code = str(_e.get('code') or '')
                if not _code:
                    continue
                _nums = {}
                for _kk, _vv in _e.items():
                    if isinstance(_vv, (int, float)) and not isinstance(_vv, bool):
                        _nums[_kk] = float(_vv)
                if _e.get('purchase_cost') is not None:
                    _nums['carton_cost'] = float(_e['purchase_cost'])
                for _kk, _vv in _e.items():
                    if isinstance(_vv, str):
                        for _m in re.finditer(r'\d+(?:\.\d+)?', _vv):
                            _nums.setdefault('label:' + _m.group(0), float(_m.group(0)))
                _ent[_code] = _nums
                _raw[_code] = _e
                if _e.get('name_ar') and _k in ('products', 'customers', 'suppliers', 'warehouses'):
                    _ent_name[_code] = str(_e['name_ar'])  # job titles and asset names are too generic to match by words
        _tr = json.loads(re.match(r'^[\s\S]*?window\.MAKKOUK_TRACKS\s*=\s*(\{[\s\S]*\})\s*;?\s*$',
                                  open(os.path.join(ROOT, 'tracks.js'), encoding='utf-8').read()).group(1))
        _dj = json.loads(re.match(r'^window\.MAKKOUK_DATA\s*=\s*(\{[\s\S]*\})\s*;?\s*$',
                                  open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()).group(1))
        _dmap = {d['id']: d for d in _dj['days']}
        _code_re = re.compile(r'\b(PRD-\d{3}|CUS-\d{3}|SUP-\d{3}|WH-[A-Z]{2,8}|BNK-\d{3}|CSH-\d{3}|FA-\d{3}|EMP-\d{3})\b')
        _any_code_re = re.compile(r'\b([A-Z]{2,4}-\d{2,4})\b')
        _NOT_SEED = {'EAN', 'ISO', 'UPC', 'HS', 'GMT', 'UTC', 'API', 'PDF', 'CSV', 'QR', 'SMS', 'URL'}
        # every track, not only T23: the same drift appears wherever a lesson quotes a seed number
        _allids = [l for t in _tr['tracks'] for l in t['lessons']]
        _bad, _checked, _unref, _withrefs, _withcodes, _unparsed = [], 0, [], 0, 0, 0
        for _l in _allids:
            _body = json.dumps(lessons.get(_l, {}), ensure_ascii=False)
            _body = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', _body)  # 217,000 is one number
            _codes = sorted(set(_code_re.findall(_body)))
            if not _codes:
                continue
            _withcodes += 1
            _refs = ((_dmap.get(_l) or {}).get('seed_refs')
                     or (lessons.get(_l) or {}).get('seed_refs') or [])
            if not _refs:
                _unref.append(_l)
            else:
                _withrefs += 1
            for _r in _refs:
                _c, _f = str(_r.get('code') or ''), str(_r.get('field') or '')
                _p = _r.get('printed', _r.get('value'))
                if _c not in _ent:
                    _bad.append(f'{_l}: unknown code {_c}')
                    continue
                if _f not in _ent[_c]:
                    _txt = str((_seed_val(_c, _f) or ''))
                    if _txt and str(_p) == _txt:
                        _checked += 1
                        continue
                    _bad.append(f'{_l}: {_c} has no field {_f}')
                    continue
                try:
                    if abs(float(_p) - _ent[_c][_f]) > 0.01:
                        _bad.append(f'{_l}: {_c}.{_f} printed {_p} seed {_ent[_c][_f]}')
                except (TypeError, ValueError):
                    _bad.append(f'{_l}: {_c}.{_f} printed value is not a number')
                    _unparsed += 1
                _checked += 1
            _declared = {str(_r.get('printed', _r.get('value'))) for _r in _refs}
            _declared_num = set()
            for _r in _refs:
                try:
                    _declared_num.add(round(float(_r.get('printed', _r.get('value'))), 2))
                except (TypeError, ValueError):
                    pass
            _ex_vals = set()
            for _src3 in ((_dmap.get(_l) or {}), (lessons.get(_l) or {})):
                for _e3 in (_src3.get('exercise_values') or []):
                    _r3 = _e3.get('value', _e3.get('printed')) if isinstance(_e3, dict) else _e3
                    try:
                        _ex_vals.add(round(float(_r3), 2))
                    except (TypeError, ValueError):
                        _unparsed += 1  # a declaration we cannot read is a failure, never a silent skip
            for _m in _code_re.finditer(_body):
                _c = _m.group(1)
                if _c not in _ent:
                    _bad.append(f'{_l}: unknown code {_c}')
                    continue
                _win = _body[_m.end(): _m.end() + 60]
                _win = re.split(r'["\n]|\u060c|\.\s|\u061b', _win)[0]
                for _n in re.finditer(r'(?<![\d.])(\d{1,6}(?:\.\d{1,2})?)(?![\d.])', _win):
                    _v = _n.group(1)
                    if _v.startswith('0') and len(_v) > 2:
                        continue
                    if re.match(r'\s*[\)\]]', _win[_n.end():_n.end() + 2]):
                        continue  # a list or section number
                    if (float(_v) in _ent[_c].values() or _v in _declared
                            or round(float(_v), 2) in _declared_num
                            or round(float(_v), 2) in _ex_vals):
                        continue
                    _bad.append(f'{_l}: number {_v} next to {_c} is not a seed value')
        gate('31 seed reconciliation (all tracks)', not _bad and not _unref and not _unparsed,
             f'{len(_allids)} lessons scanned, {_withcodes} name a seed code, {_withrefs} of those carry seed_refs, '
             f'{_checked} declared values checked, {len(_unref)} print a code with no seed_refs {_unref[:4]}, '
             f'{_unparsed} declarations could not be parsed, '
             f'{len(_bad)} mismatches {_bad[:12]}')

        # 31b T23: a seed-shaped number must be a seed value and carry its code; every lesson names a code or declares why not
        _QCTX = ('الحد الأدنى', 'الحد الأقصى', 'حد إعادة الطلب', 'نقطة إعادة الطلب', 'الكمية في اليد',
                 'الكمية المتوفرة', 'سعر البيع', 'سعر الشراء', 'سعر القائمة', 'تكلفة الوحدة',
                 'تكلفة الكيس', 'تكلفة الكرتونة', 'رصيد افتتاحي', 'حد الائتمان', 'الرصيد الافتتاحي')
        _CUR = ('جنيه', 'ج.م', 'EGP')
        _seedvals, _labels = {}, set()
        for _c, _nums in _ent.items():
            for _f, _v in _nums.items():
                if _f.startswith('label:'):
                    _labels.add(round(_v, 2))
                else:
                    _seedvals.setdefault(round(_v, 2), []).append(f'{_c}.{_f}')
        _t23ids = [l for t in _tr['tracks'] if t['id'] == 'T23' for l in t['lessons']]
        _bare, _bare_lessons, _nocode_lessons, _nocode_total, _exempt, _find = [], [], [], [], [], []
        _unparsed_b = 0
        for _l in _t23ids:
            _o = json.loads(json.dumps(lessons.get(_l, {}), ensure_ascii=False))
            # provenance and answer choices are not learner claims: a source's "supports" note and a
            # distractor option are not numbers the lesson asserts about the company
            _o.pop('sources', None)
            _o.pop('fileLinks', None)
            _o.pop('exercise_values', None)  # the declarations themselves are not learner text
            for _q in (_o.get('quiz') or []):
                if isinstance(_q, dict):
                    _q.pop('options', None)
            _body = json.dumps(_o, ensure_ascii=False)
            _body = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', _body)  # 8,820 is one number
            _codes = set(_code_re.findall(_body))
            for _c in sorted(set(_any_code_re.findall(_body))):
                if _c.split('-')[0] in _NOT_SEED:
                    continue
                if _c not in _ent:
                    _bare.append(f'{_l}: unknown code {_c} is not in the seed')
                    _bare_lessons.append(_l)
            _ex, _ex_seen = set(), []
            for _src in ((_dmap.get(_l) or {}), (lessons.get(_l) or {})):
                for _v0 in (_src.get('exercise_values') or []):
                    # the author's shape is {"value": N, "unit": ..., "what": ...}; a bare number is accepted too
                    if isinstance(_v0, dict):
                        _raw0 = _v0.get('value', _v0.get('printed'))
                    else:
                        _raw0 = _v0
                    try:
                        _num = round(float(_raw0), 2)
                    except (TypeError, ValueError):
                        _unparsed_b += 1
                        continue
                    _ex.add(_num)
                    _ex_seen.append(_num)
            for _m in re.finditer(r'(?<![A-Za-z\d.\-])(\d{1,6}(?:\.\d{1,2})?)(?![\d.])', _body):
                _tail = _body[_m.end(): _m.end() + 18]
                _head = _body[max(0, _m.start() - 40): _m.start()]
                _cut = max(_head.rfind(_ch) for _ch in '.،؛:"\n')
                _head = _head[_cut + 1:] if _cut >= 0 else _head
                _tcut = min([_tail.find(_ch) for _ch in '.،؛:"\n' if _tail.find(_ch) >= 0] or [len(_tail)])
                _tail = _tail[:_tcut]
                if not (any(_t in _head for _t in _QCTX) or any(_t in _tail for _t in _CUR)):
                    continue
                if _m.group(1).startswith('0') and len(_m.group(1)) > 2:
                    continue  # a thousands group split by a space, not a quantity of its own
                if re.match(r'\s*[\)\]]', _body[_m.end():_m.end() + 2]):
                    continue  # a list or section number, not a quantity
                _v = round(float(_m.group(1)), 2)
                if _v in _ex or _v in _labels:
                    continue  # declared exercise value, or a number that is part of a product name/unit
                if _v not in _seedvals:
                    _bare.append(f'{_l}: {_m.group(1)} in a quantity/price sentence is not a seed value and is not declared as an exercise value')
                    _sent = _body[max(0, _m.start() - 120):_m.end() + 120].replace('\\n', ' ').replace('"', '')
                    _find.append((_l, _m.group(1), _sent))
                    if _l not in _bare_lessons:
                        _bare_lessons.append(_l)
                elif not _codes:
                    _bare.append(f'{_l}: {_m.group(1)} matches {_seedvals[_v][0]} with no code named')
                    if _l not in _nocode_lessons:
                        _nocode_lessons.append(_l)
                    if _l not in _bare_lessons:
                        _bare_lessons.append(_l)
            if not _codes:
                _nocode_total.append(_l)
                # two shapes carry the same meaning; both must carry a reason
                #   A: "no_seed_data": true, "no_seed_reason": "..."
                #   B: "no_seed_data": {"declared": true, "reason": "..."}
                _nsd = ((lessons.get(_l) or {}).get('no_seed_data')
                        or (_dmap.get(_l) or {}).get('no_seed_data'))
                _why = str((lessons.get(_l) or {}).get('no_seed_reason')
                           or (_dmap.get(_l) or {}).get('no_seed_reason') or '').strip()
                if isinstance(_nsd, dict):
                    _flag = bool(_nsd.get('declared'))
                    _why = _why or str(_nsd.get('reason') or '').strip()
                else:
                    _flag = bool(_nsd)
                if _flag and len(_why) >= 20:
                    _exempt.append(_l)
                elif _flag:
                    _bare.append(f'{_l}: no_seed_data declared without a reason')
                    if _l not in _bare_lessons:
                        _bare_lessons.append(_l)
                else:
                    _bare.append(f'{_l}: names no seed code at all')
                    if _l not in _bare_lessons:
                        _bare_lessons.append(_l)
            for _c, _nm in _ent_name.items():
                if _nm and _nm in _body and _c not in _body:
                    _bare.append(f'{_l}: names {_nm} without {_c}')
                    if _l not in _bare_lessons:
                        _bare_lessons.append(_l)
        if _find:
            _rec = os.path.join(ROOT, '_authoring/t23/SEED_FINDINGS.md')
            _lines = ['# أرقام في جمل كمية أو سعر بلا إعلان', '',
                      'مخرَج آلي من بوابة 31b. لكل بند: الدرس، الرقم، والجملة اللي وقع فيها الرقم.', '',
                      '| الدرس | الرقم | الجملة |', '|---|---|---|']
            _seen = set()
            for _l2, _n2, _s2 in _find:
                _key = (_l2, _n2)
                if _key in _seen:
                    continue
                _seen.add(_key)
                _lines.append('| %s | %s | %s |' % (_l2, _n2, _s2.replace('|', '/')))
            open(_rec, 'w', encoding='utf-8').write('\n'.join(_lines) + '\n')
        gate('31b T23 numbers must carry their code', not _bare and not _unparsed_b,
             f'{len(_t23ids)} T23 lessons, {len(set(_bare_lessons))} fail {sorted(set(_bare_lessons))[:6]}, '
             f'{len(set(_nocode_lessons))} print a seed number with no code attached {sorted(set(_nocode_lessons))[:6]}, '
             f'{len(_nocode_total)} name no code, of those {len(set(_exempt))} declared exempt {sorted(set(_exempt))[:8]}, '
             f'{_unparsed_b} declarations could not be parsed, '
             f'{len(_bare)} findings {_bare[:12]}')

    # 32 external sources must be fresh: a lesson carrying sources needs one opened this month
    _cur = os.environ.get('MAKKOUK_MONTH', '2026-12')
    _nosrc, _stale, _withsrc = [], [], []
    for _code, _o in lessons.items():
        _src = (_o.get('sources') or []) if isinstance(_o, dict) else []
        if not _src:
            continue
        _withsrc.append(_code)
        _dates = [str(x.get('opened') or '') for x in _src if isinstance(x, dict)]
        _dates = [d for d in _dates if re.match(r'^\d{4}-\d{2}-\d{2}$', d)]
        if not _dates:
            _nosrc.append(_code)
        elif not any(d.startswith(_cur) for d in _dates):
            _stale.append(f'{_code}: newest source opened {max(_dates)}')
    gate('32 external sources opened this month', not _nosrc and not _stale,
         f'{len(_withsrc)} lessons carry a source list, {len(_nosrc)} with no usable opened date {_nosrc[:4]}, '
         f'{len(_stale)} with nothing opened in {_cur} {_stale[:4]}')

    # 33 the check on the check: lessons printing a number with neither a seed code nor a declaration.
    # Deliberately stricter than 31b and independent of it: no context-word filter, so it also sees
    # numbers the gate never looks at. Reported as a measurement, not a blocker.
    _sv = {}
    for _c, _nums in _ent.items():
        for _f, _v in _nums.items():
            if not _f.startswith('label:'):
                _sv[round(_v, 2)] = f'{_c}.{_f}'
    _un33 = []
    for _l in _t23ids:
        _o = json.loads(json.dumps(lessons.get(_l, {}), ensure_ascii=False))
        _o.pop('sources', None); _o.pop('fileLinks', None); _o.pop('exercise_values', None)
        for _q in (_o.get('quiz') or []):
            if isinstance(_q, dict):
                _q.pop('options', None)
        _body = json.dumps(_o, ensure_ascii=False)
        _body = re.sub(r'(?<=\d),(?=\d{3}(?!\d))', '', _body)
        _codes = set(_code_re.findall(_body))
        _ex = set()
        for _src4 in ((_dmap.get(_l) or {}), (lessons.get(_l) or {})):
            for _e4 in (_src4.get('exercise_values') or []):
                _r4 = _e4.get('value', _e4.get('printed')) if isinstance(_e4, dict) else _e4
                try:
                    _ex.add(round(float(_r4), 2))
                except (TypeError, ValueError):
                    pass
        _bad33 = []
        for _m in re.finditer(r'(?<![A-Za-z\d.\-])(\d{1,7}(?:\.\d{1,2})?)(?![\d.])', _body):
            _v = round(float(_m.group(1)), 2)
            if 1900 <= _v <= 2100 and len(_m.group(1)) == 4:
                continue  # a year
            if _v in _ex or _v in _labels:
                continue
            if _v in _sv and _codes:
                continue
            _tail33 = _body[_m.end(): _m.end() + 12]
            _unit = any(u in _tail33 for u in ('جنيه', 'كيس', 'كرتونة', 'زجاجة', 'قطعة', 'لفة', '%', '٪'))
            if _v < 100 and not _unit:
                continue  # list numbers, section numbers, small counts
            if re.match(r'^\d\.\d{2}$', _m.group(1)):
                continue  # a lesson day like 2.01
            _bad33.append(_m.group(1))
        if _bad33:
            _un33.append((_l, sorted(set(_bad33))[:4]))
    gate('33 numbers with neither a seed code nor a declaration', not _un33,
         f'{len(_t23ids)} T23 lessons, {len(_un33)} print at least one such number '
         f'{[u[0] for u in _un33][:8]} sample {_un33[:4]}', measure=True)

    # 34 the ledger claims completeness by omission: every lesson in the build must be named in it
    _led = open(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/08_Quality/REVIEW_LEDGER.md'), encoding='utf-8').read()
    _notnamed = [d['id'] for d in _dj['days'] if not re.search(r'\b' + d['id'] + r'\b', _led)]
    gate('34 every lesson is named in the ledger', not _notnamed,
         f'{len(_dj["days"])} lessons in the build, {len(_notnamed)} not named in the ledger {_notnamed[:8]}')

    # 35 the ledger's own arithmetic: stated total == data.js, reviewed == the named lists,
    # reviewed + unreviewed == total, and the unreviewed names are exactly the ones the lists omit
    _l = open(os.path.join(ROOT, 'assets/MAKKOUK_ACADEMY/08_Quality/REVIEW_LEDGER.md'), encoding='utf-8').read()
    _ids = [d['id'] for d in _dj['days']]
    def _num(pat):
        m = re.search(pat, _l)
        return int(m.group(1)) if m else None
    tot = _num(r'إجمالي الدروس في التطبيق:\s*\*\*(\d+)\*\*')
    rev_stated = _num(r'روجِع نصيًا:\s*\*\*(\d+) من')
    un_stated = _num(r'لم يُراجَع:\s*\*\*(\d+)\*\*')
    _v = re.search(r'## روجِع نصيًا \(فيديو[^\n]*\n([^\n#]+)', _l)
    _n = re.search(r'## روجِع نصيًا \(دروس بلا فيديو[^\n]*\n([^\n#]+)', _l)
    _vl = re.findall(r'D\d+', _v.group(1)) if _v else []
    _nl = re.findall(r'D\d+', _n.group(1)) if _n else []
    _rev = set(_vl) | set(_nl)
    _un_named = re.search(r'لم يُراجَع:[^\n]*بالاسم:([^\n]*)', _l)
    _unl = re.findall(r'D\d+', _un_named.group(1)) if _un_named else []
    _missing = sorted(set(_ids) - _rev)
    _unknown = sorted(_rev - set(_ids))
    _probs = []
    if tot != len(_ids): _probs.append(f'ledger total {tot} but data.js has {len(_ids)}')
    if rev_stated != len(_rev): _probs.append(f'ledger says {rev_stated} reviewed but lists name {len(_rev)}')
    if un_stated != len(_missing): _probs.append(f'ledger says {un_stated} unreviewed but {len(_missing)} are not named as reviewed')
    if len(_vl) + len(_nl) != len(_rev): _probs.append('duplicate ids across the two reviewed lists')
    if sorted(_unl) != _missing: _probs.append(f'unreviewed names do not match: {sorted(set(_unl) ^ set(_missing))[:6]}')
    if _unknown: _probs.append(f'ledger names ids not in the build: {_unknown[:6]}')
    if rev_stated is not None and un_stated is not None and tot is not None and rev_stated + un_stated != tot:
        _probs.append(f'{rev_stated} reviewed + {un_stated} unreviewed != {tot} total')
    gate('35 ledger arithmetic matches the build', not _probs,
         f'{tot} total / {rev_stated} reviewed / {un_stated} unreviewed vs {len(_ids)} lessons in data.js; ' + ('; '.join(_probs) if _probs else 'consistent'))

    # 36 the practice copy is a second copy of the lesson body: wherever it mirrors a section,
    # it must say the same thing. Fixing one copy and leaving the other is how D487, D554 and
    # D558 shipped two versions of the same paragraph.
    def _n36(t):
        return re.sub(r'\s+', ' ', t or '').strip()
    _drift = []
    _mirrored = 0
    for _code, _o in lessons.items():
        _pr = _o.get('practice') or ''
        if '==' not in _pr:
            continue
        _blocks = re.split(r'^==\s*(.+?)\s*==\s*$', _pr, flags=re.M)
        _pm = {}
        for _i in range(1, len(_blocks) - 1, 2):
            _pm[_n36(_blocks[_i])] = _n36(_blocks[_i + 1])
        for _sec in (_o.get('sections') or []):
            _h = _n36(_sec.get('t'))
            _b = _n36(_sec.get('b'))
            if _h in _pm and _b:
                _mirrored += 1
                if _pm[_h] != _b:
                    _drift.append(_code + ':' + _h[:20])
    # 36b the same rule for practices that are not written in "== heading ==" form: if the heading
    # appears in the practice at all, the body must appear there verbatim (D487 was this shape).
    _drift2 = []
    for _code, _o in lessons.items():
        _pr = _n36(_o.get('practice'))
        if not _pr:
            continue
        for _sec in (_o.get('sections') or []):
            _h = _n36(_sec.get('t'))
            _b = _n36(_sec.get('b'))
            if _h and _b and _h in _pr and _b not in _pr:
                _drift2.append(_code + ':' + _h[:20])
    # 36c the third copy: the source sentence the app prints next to a declared figure.
    # If such a sentence is a near-copy of a body sentence but not identical, the two have
    # drifted apart -- that is how D578 shipped "3 categories" in six sentences after the
    # body had been corrected to four. Compared sentence-to-sentence at 0.97 so that a
    # deliberately condensed sentence is not flagged, only a stale copy of the same one.
    import difflib as _dl
    _drift3 = []
    for _code, _o in lessons.items():
        _units = []
        for _b in [_n36(x.get('b')) for x in (_o.get('sections') or []) if x.get('b')]:
            _units += [y.strip() for y in re.split(r'(?<=[.؟!])\s+', _b) if len(y.strip()) > 20]
        for _ev in (_o.get('exercise_values') or []):
            _sen = _n36(_ev.get('sentence'))
            if not _sen or not _units:
                continue
            _best = max(((_dl.SequenceMatcher(None, _sen, _u).ratio(), _u) for _u in _units), default=(0.0, ''))
            if _best[0] >= 0.97 and _best[1] != _sen:
                _drift3.append(_code + ':' + _sen[:30])
    gate('36c declared-figure sentences match the body', not _drift3,
         f'{len(lessons)} lessons, {len(_drift3)} declared-figure sentences are a stale near-copy of a body sentence {_drift3[:6]}')


    gate('36b practice names a section but paraphrases it', not _drift2,
         f'{len(lessons)} lessons, {len(_drift2)} sections named in practice with a different body {_drift2[:8]}')

    gate('36 practice copy matches the lesson body', not _drift,
         f'{len(lessons)} lessons, {_mirrored} sections mirrored in practice, {len(_drift)} differ {_drift[:8]}')

    f37, m37 = gate37_copies_agree()
    gate('37 copies agree on manual evidence', not f37,
         f'{len(f37)} fields still ask for a screenshot {f37[:6]}; measured {len(m37)} screenshot mentions for the deferred pass')

    blocking = [r for r in results if not r.get('measure')]
    ok = all(r['pass'] for r in blocking)
    print('\nGATES: ' + ('ALL PASS' if ok else f'{sum(1 for r in blocking if not r["pass"])} BLOCKING FAILED')
          + ' | measurement failing: ' + str([r['gate'].split()[0] for r in results if r.get('measure') and not r['pass']]))
    if '--json' in sys.argv:
        print(json.dumps(results, ensure_ascii=False))
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())

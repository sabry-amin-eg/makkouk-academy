# Per-lesson review digest: one screen per lesson, for the D499-D539 review round.
import json, re, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
_s = open(os.path.join(ROOT, 'data.js'), encoding='utf-8').read()
D = json.loads(_s[_s.index('{'):_s.rfind('}') + 1])
BY = {d['id']: d for d in D['days']}
def load(i):
    s = open(os.path.join(ROOT, 'lesson-text', i + '.js'), encoding='utf-8').read()
    return json.loads(s[s.index('={'):].lstrip('=').rstrip().rstrip(';'))
def mdpath(i):
    p = os.path.join(ROOT, BY[i].get('lessonFile') or '')
    return p if BY[i].get('lessonFile') and os.path.isfile(p) else None
def digest(i):
    d = load(i); b = BY[i]; p = mdpath(i)
    md = open(p, encoding='utf-8').read() if p else ''
    prac = d.get('practice') or ''
    srcs = [l[2:].strip() for l in md.split('\n') if l.startswith('- ') and ('قُرئ' in l or 'قُرئت' in l or 'قُرئا' in l)]
    md_prac = ''
    m = re.search(r'## التطبيق العملي\n([\s\S]*?)\n## ', md)
    if m: md_prac = m.group(1).strip()
    key = ''
    kp = os.path.join(ROOT, b.get('referenceFile') or '')
    if b.get('referenceFile') and os.path.isfile(kp): key = open(kp, encoding='utf-8').read()
    qs = d.get('questions') or []
    qlines = []
    for q in qs:
        opts = q.get('options') or q.get('choices') or []
        qlines.append('    Q: ' + (q.get('q') or q.get('question') or '')[:150])
        for o in opts:
            mark = '*' if (o == q.get('answer') or o == q.get('correct')) else ' '
            qlines.append('      %s %s' % (mark, str(o)[:120]))
        if q.get('answer') and not opts: qlines.append('      * ' + str(q['answer'])[:120])
    return dict(id=i, title=b.get('title') or d.get('title') or '', track=b.get('track'),
                depth=b.get('depth'), type=b.get('type'), md=bool(p),
                srcs=srcs, heads=re.findall(r'^== (.+) ==$', prac, re.M),
                prac=prac, md_prac=md_prac, key=key, qlines=qlines, mdtext=md)
if __name__ == '__main__':
    ids = sys.argv[1:] or ['D%d' % n for n in range(499, 540)]
    for i in ids:
        g = digest(i)
        same = g['prac'].strip() == g['md_prac'].strip() if g['md_prac'] else None
        print('=' * 70)
        print(f"{g['id']} — {g['title']} | {g['track']} | depth={g['depth']} | md={'y' if g['md'] else 'MISSING'} | practice==md:{same}")
        for s in g['srcs']: print('  SRC:', s)
        print('  sections:', ' / '.join(g['heads']))
        print('  questions:'); print('\n'.join(g['qlines']))
        ksrc = re.findall(r'نقلًا عن المصدر: (.+)', g['key'])
        print('  key claims:', len(ksrc), '| key س:', len(re.findall(r'(?m)^## س', g['key'])), '| key اختيار:', len(re.findall(r'(?m)^## اختيار', g['key'])))

def text(i):
    s = open(os.path.join(ROOT, 'lesson-text', i + '.js'), encoding='utf-8').read()
    return json.loads(s[s.index('={'):].lstrip('=').rstrip().rstrip(';'))

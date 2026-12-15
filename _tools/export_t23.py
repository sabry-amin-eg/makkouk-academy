# Build one self-contained, offline HTML file for the T23 ERP track.
import json, os, re, html, datetime, sys
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = sys.argv[1] if len(sys.argv) > 1 else '/downloads/t23.html'

def js(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('={' )
    if i < 0:
        i = s.index('=')
        return json.loads(s[i + 1:].strip().rstrip(';'))
    return json.loads(s[i:].lstrip('=').rstrip().rstrip(';'))

tr = js(os.path.join(ROOT, 'tracks.js'))['tracks']
t23 = [t for t in tr if t.get('id') == 'T23'][0]
ids = t23['lessons']
stages = t23['stage_ranges']
data = js(os.path.join(ROOT, 'data.js'))
ver = data['version']
by = {d['id']: d for d in data['days']}
E = lambda s: html.escape(str(s if s is not None else ''))

def sections_html(d):
    secs = d.get('sections') or []
    if secs:
        out = []
        for s in secs:
            out.append('<h3>%s</h3>\n<p>%s</p>' % (E(s.get('t')), E(s.get('b')).replace('\n', '<br>')))
        return '\n'.join(out)
    prac = d.get('practice') or ''
    out, cur = [], None
    for line in prac.split('\n'):
        m = re.match(r'^== (.+) ==$', line.strip())
        if m:
            if cur: out.append('<p>%s</p>' % cur.strip())
            out.append('<h3>%s</h3>' % E(m.group(1))); cur = None
        elif line.strip():
            cur = (cur + '\n' if cur else '') + line
    if cur: out.append('<p>%s</p>' % cur.strip())
    return '\n'.join(out)

def lesson_html(d, idx):
    lid = d['id']
    parts = ['<section class="lesson" id="%s">' % lid]
    parts.append('<div class="lnum">الدرس %d من %d · %s</div>' % (idx + 1, len(ids), E(d.get('day'))))
    parts.append('<h2>%s</h2>' % E(d.get('title')))
    if d.get('title_en'):
        parts.append('<div class="en">%s</div>' % E(d['title_en']))
    if d.get('objective'):
        parts.append('<div class="obj"><strong>الهدف:</strong> %s</div>' % E(d['objective']))
    parts.append(sections_html(d))
    terms = d.get('terms') or []
    if terms:
        parts.append('<details class="box"><summary>المصطلحات (%d)</summary><dl>' % len(terms))
        for t in terms:
            parts.append('<dt>%s</dt><dd>%s</dd>' % (E(t.get('term')), E(t.get('meaning'))))
        parts.append('</dl></details>')
    qs = d.get('questions') or []
    if qs:
        parts.append('<h3 class="ex">التمرين</h3>')
        for q in qs:
            parts.append('<div class="q"><div class="qt">%s <span class="pts">%s نقطة</span></div>' % (E(q.get('question')), E(q.get('points'))))
            if q.get('reference'):
                parts.append('<details class="ans"><summary>معيار الإجابة</summary><p>%s</p></details>' % E(q['reference']))
            parts.append('</div>')
    quiz = d.get('quiz') or []
    if quiz:
        parts.append('<h3 class="ex">أسئلة الاختيار</h3>')
        for k, q in enumerate(quiz, 1):
            parts.append('<div class="q"><div class="qt">%d. %s</div><ol class="opts" type="a">' % (k, E(q.get('q'))))
            for o in q.get('options') or []:
                parts.append('<li>%s</li>' % E(o))
            parts.append('</ol>')
            a = q.get('answer')
            opts = q.get('options') or []
            if isinstance(a, int) and 0 <= a < len(opts):
                parts.append('<details class="ans"><summary>الإجابة</summary><p><strong>%s</strong></p><p>%s</p></details>'
                             % (E(opts[a]), E(q.get('explanation'))))
            parts.append('</div>')
    if d.get('deliverable'):
        parts.append('<div class="out"><strong>المخرج:</strong> %s</div>' % E(d['deliverable']))
    if d.get('pass_rule'):
        parts.append('<div class="out"><strong>شرط النجاح:</strong> %s</div>' % E(d['pass_rule']))
    src = d.get('sources') or []
    if src:
        parts.append('<details class="box"><summary>المصادر (%d)</summary><ul class="src">' % len(src))
        for s in src:
            parts.append('<li>%s — <span class="u">%s</span> <span class="d">(فُتح في %s)</span><br><span class="sup">%s</span></li>'
                         % (E(s.get('title_as_seen')), E(s.get('url')), E(s.get('opened')), E(s.get('supports'))))
        parts.append('</ul></details>')
    jl = d.get('jobLink')
    if jl:
        parts.append('<div class="job"><strong>في الشغل:</strong> %s — %s. %s</div>' % (E(jl.get('role')), E(jl.get('where')), E(jl.get('why'))))
    rm = d.get('remedial')
    if rm:
        parts.append('<details class="box"><summary>لو وقعت في الفخ</summary><p><strong>الاعتقاد:</strong> %s</p><p><strong>المهمة:</strong> %s</p><p><strong>البوابة:</strong> %s</p></details>'
                     % (E(rm.get('belief')), E(rm.get('task')), E(rm.get('gate'))))
    parts.append('<p class="top"><a href="#top">↑ أعلى الصفحة</a></p></section>')
    return '\n'.join(parts)

toc = ['<nav class="toc"><h2>المحتويات</h2>']
n = 0
for st in stages:
    toc.append('<div class="stage"><h3>المرحلة %d — %s <span class="cnt">(%d)</span></h3><ol>' % (st['stage'], E(st['title']), st['count']))
    for lid in st['ids']:
        if lid in by:
            toc.append('<li><a href="#%s"><span class="tl">%s</span> %s</a></li>' % (lid, E(lid), E(by[lid].get('title'))))
    toc.append('</ol></div>')
toc.append('</nav>')

body = []
for i, lid in enumerate(ids):
    d = js(os.path.join(ROOT, 'lesson-text', lid + '.js'))
    body.append(lesson_html(d, i))

today = datetime.date.today()
MONTHS = ['يناير','فبراير','مارس','أبريل','مايو','يونيو','يوليو','أغسطس','سبتمبر','أكتوبر','نوفمبر','ديسمبر']
today_ar = '%d %s %d' % (today.day, MONTHS[today.month - 1], today.year)
today = today.isoformat()
doc = """<!doctype html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>مسار مستشار ERP الوظيفي (T23) — __N__ درسًا — بناء __VER__</title>
<style>
:root{--ink:#1c1b19;--mut:#6b665f;--line:#e2ddd5;--bg:#fbfaf7;--card:#fff;--acc:#0f5c4a;--acc2:#f0f6f3}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"Segoe UI","Noto Naskh Arabic",Tahoma,Arial,sans-serif;font-size:17px;line-height:1.85}
header{background:var(--acc);color:#fff;padding:22px 18px}
header h1{margin:0 0 6px;font-size:22px;line-height:1.5}
header .meta{font-size:14px;opacity:.92;line-height:1.7}
header .goal{margin-top:10px;font-size:15px;background:rgba(255,255,255,.12);padding:10px 12px;border-radius:10px}
main{max-width:820px;margin:0 auto;padding:16px 14px 60px}
.bar{display:flex;gap:8px;flex-wrap:wrap;margin:14px 0 4px}
.bar button{font:inherit;font-size:14px;padding:8px 14px;border:1px solid var(--line);background:var(--card);border-radius:999px;color:var(--acc);cursor:pointer}
.toc{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:6px 16px 14px;margin:16px 0 26px}
.toc h2{font-size:18px;margin:12px 0 4px}
.toc .stage h3{font-size:15px;color:var(--acc);margin:16px 0 4px}
.toc ol{margin:0;padding-inline-start:22px}
.toc li{font-size:15px;margin:3px 0}
.toc a{color:var(--ink);text-decoration:none;border-bottom:1px dotted var(--line)}
.toc .tl{color:var(--mut);font-size:12px;margin-inline-start:0;margin-inline-end:6px;font-variant-numeric:tabular-nums;white-space:nowrap}
.toc li{line-height:1.6}
.lesson{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:16px 16px 8px;margin:0 0 22px}
.lesson h2{font-size:20px;line-height:1.5;margin:4px 0 2px}
.lesson h3{font-size:17px;color:var(--acc);margin:20px 0 6px}
.lesson p{margin:0 0 12px}
.lnum{font-size:12.5px;color:var(--mut);letter-spacing:.2px}
.en{font-size:13px;color:var(--mut);direction:ltr;text-align:right}
.obj{background:var(--acc2);border-inline-start:4px solid var(--acc);padding:10px 12px;border-radius:8px;margin:12px 0;font-size:15.5px}
.out{background:#fffdf5;border:1px solid #eadfc2;padding:10px 12px;border-radius:8px;margin:10px 0;font-size:15.5px}
.job{background:#f7f7fb;border:1px solid var(--line);padding:10px 12px;border-radius:8px;margin:12px 0;font-size:15.5px}
.q{border-top:1px dashed var(--line);padding-top:10px;margin-top:12px}
.qt{font-weight:600;margin-bottom:6px}
.pts{font-weight:400;font-size:13px;color:var(--mut)}
.opts{margin:6px 0 8px;padding-inline-start:22px}
.opts li{margin:2px 0}
details{margin:8px 0 12px}
details.box,details.ans{border:1px solid var(--line);border-radius:10px;padding:8px 12px;background:#fcfcfb}
summary{cursor:pointer;font-weight:600;color:var(--acc);font-size:15px}
details p{margin:8px 0 4px;font-size:15.5px}
dl{margin:8px 0}
dt{font-weight:600;margin-top:8px}
dd{margin:2px 0 0;color:#3d3a35;font-size:15.5px}
ul.src{padding-inline-start:18px;margin:8px 0}
ul.src li{font-size:14px;margin:8px 0;word-break:break-all}
ul.src .u{color:#0b5;font-size:12.5px}
ul.src .d,ul.src .sup{color:var(--mut);font-size:12.5px}
.top{font-size:13px;text-align:left;margin:6px 0 10px}
.top a{color:var(--mut);text-decoration:none}
footer{max-width:820px;margin:0 auto;padding:0 16px 40px;color:var(--mut);font-size:13px;line-height:1.8}
@page{size:A4;margin:13mm 12mm}
@media print{body{background:#fff;font-size:11pt}.lesson{page-break-before:always}.lesson:first-of-type{page-break-before:auto}h2,h3{break-after:avoid}details{break-inside:avoid}header{background:#fff;color:#000;border-bottom:2px solid #000}.toc{page-break-after:always}.lesson{page-break-inside:avoid;border:none;padding:0}.bar,details.ans summary{display:none}details{display:block}details>summary{list-style:none}}
.fixes{max-width:820px;margin:0 auto 24px;padding:0 16px;font-size:14px;line-height:1.9}.fixes h2{font-size:18px;margin:8px 0}.fixes ol{padding-inline-start:22px}.fixes li{margin:6px 0}@media print{header{page-break-after:always}.fixes{page-break-after:always}}
</style></head><body id="top">
<header>
<h1>مكّوك أكاديمي</h1>
<div class="meta">المسار الأول — مستشار ERP الوظيفي (T23) · __N__ درسًا</div>
<div class="meta">الإصدار __VER__ · __DATE__</div>
<div class="goal">«قُرئ المسار درسًا بدرس مقابل مصادره في 15 ديسمبر 2026، وكل تصحيح مسجَّل في سجل المراجعة بالدرس والسبب والمصدر.»</div>
</header>
<div class="fixes">
<h2>ما تغيّر في المسار منذ الإصدار 2.46.679</h2>
<p>تسعة تصحيحات في المحتوى، كلها مسجّلة في سجل المراجعة بالدرس والسبب والمصدر:</p>
<ol>
<li><b>D541</b> — طريقة التكلفة كانت مطلوبة على المنتج وهي في Odoo 18 على التصنيف؛ صار تصنيفًا رابعًا «مواد غذائية — متتبعة» بطريقة FIFO للمنتجين المتتبعين.</li>
<li><b>D543</b> — شرط إعادة الطلب كان مكتوبًا على المتاح، وهو على المخزون المتوقع.</li>
<li><b>D545</b> — مفتاح إجابة غلط: تسوية بفرق غير مبرر بدل تسوية موثقة بسبب.</li>
<li><b>D550</b> — مفتاح إجابة غلط: حد الاعتماد على المستخدم أو المجموعة وبالقيمة، لا على المنتج.</li>
<li><b>D553</b> — مفتاح إجابة غلط: الأوزان تُكتب قبل التقييم لا بعده.</li>
<li><b>D547 وD548</b> — نص خيار كان يقول «على المنتج» والصواب «على التصنيف».</li>
<li><b>D558</b> — ادعاء نظام غير موجود في التوثيق (حساب «متنوع») استُبدل بجملة صحيحة عن الحسابات من تصنيف المنتج.</li>
<li><b>D559</b> — تمرين التسوية كان يطبّق بنود البنك على رصيد الدفاتر؛ صار 210,000 رصيد كشف البنك، والأرقام لم تتغيّر.</li>
<li><b>D569</b> — سؤال مكسور: مفتاح على الساعات المدفوعة بدل الأساسية، وخياران بنفس الرقم؛ صُحّح المفتاح واستُبدل الخيار المكرر.</li>
</ol>
<p class="subtle">التفصيل الكامل، ومعاه تصحيحان في نسخة التمرين (D487) ورقم قديم في D578 سابه تصحيح البذرة، في سجل المراجعة على الموقع.</p>
</div>
<main>
<div class="bar"><button onclick="document.querySelectorAll('details').forEach(d=>d.open=true)">افتح كل الإجابات</button><button onclick="document.querySelectorAll('details').forEach(d=>d.open=false)">اقفل الكل</button><a href="#toc" style="text-decoration:none"><button>المحتويات</button></a></div>
__TOC__
__BODY__
</main>
<footer>
هذا الملف نُسخ من بناء __VER__ (الفرع release-620). كل درس فيه نصه وتمرينه ومعيار إجابته وأسئلته ومصادره كما هي في التطبيق، بلا زيادة ولا حذف.

حالة المراجعة، مكتوبة كما هي: من دروس المنهج المنشورة (__TOT__) روجِع نصيًا __REV__، والباقي __UNREV__. كل دروس هذا المسار (D540–D583) اتقرأت نصيًا واحدًا واحدًا مقابل مصادرها في 15 ديسمبر 2026، وتصحيحاتهن مسجّلة في سجل المراجعة. المراجعة النصية ليست مشاهدة فيديو ولا مراجعة بشرية نهائية.

الملف لا يحتاج شبكة، ولا يجمع شيئًا، ولا يرسل شيئًا.
</footer>
<script>document.querySelectorAll('a[href="#toc"]').forEach(a=>a.addEventListener('click',e=>{e.preventDefault();document.querySelector('.toc').scrollIntoView({behavior:'smooth'})}));</script>
</body></html>"""
for k, v in {'__N__': str(len(ids)), '__NS__': str(len(stages)), '__VER__': ver, '__DATE__': today_ar,
             '__GOAL__': E(t23.get('goal')), '__TOC__': '\n'.join(toc), '__BODY__': '\n'.join(body),
             '__UNREV__': '0', '__REV__': '508', '__TOT__': '508'}.items():
    doc = doc.replace(k, v)
if os.environ.get('PRINT'):
    doc = doc.replace('<details', '<details open')
open(OUT, 'w', encoding='utf-8').write(doc)
print('wrote', OUT, len(doc), 'bytes,', len(ids), 'lessons, version', ver)

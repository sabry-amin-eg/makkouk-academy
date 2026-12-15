// equations-index.mjs — builds the central list of every numeric claim the
// lesson texts state, with its recomputed value.
// Usage: node _checks/equations-index.mjs [--check]
//   writes assets/MAKKOUK_ACADEMY/08_Quality/EQUATIONS_INDEX.md
//   --check  exits 1 if any claim fails to recompute (does not write)
// Same parser as figures.mjs, but it emits the list instead of only counting.
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const dir = path.join(root, 'lesson-text');
const outFile = path.join(root, 'assets/MAKKOUK_ACADEMY/08_Quality/EQUATIONS_INDEX.md');
const checkOnly = process.argv.includes('--check');

const AR = { '٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9','٫':'.','٬':'' };
const norm = s => s.replace(/[٠-٩٫٬]/g, c => AR[c] ?? c).replace(/[−–—]/g, '-');
const num = s => Number(s.replace(/,/g, '').replace(/\.$/, ''));
const fmt = n => String(Number(n.toPrecision(6)));

function loadLesson(file) {
  const src = fs.readFileSync(file, 'utf8');
  const i = src.indexOf('={');
  if (i < 0) throw new Error('no object literal in ' + file);
  let body = src.slice(i + 1).trim();
  if (body.endsWith(';')) body = body.slice(0, -1);
  return JSON.parse(body);
}

function strings(node, out = [], trail = '') {
  if (typeof node === 'string') {
    const prose = node.replace(/```[\s\S]*?```/g, ' ');
    if (prose.trim()) out.push({ field: trail || 'root', text: prose });
  } else if (Array.isArray(node)) {
    node.forEach((v, i) => strings(v, out, `${trail}[${i}]`));
  } else if (node && typeof node === 'object') {
    for (const [k, v] of Object.entries(node)) strings(v, out, trail ? `${trail}.${k}` : k);
  }
  return out;
}

function evaluate(expr) {
  const tokens = expr.match(/(\d[\d,\.]*|[+\-×*÷/])/g);
  if (!tokens) return null;
  const nums = [], ops = [];
  for (const t of tokens) {
    if (/^\d/.test(t)) nums.push(num(t));
    else ops.push(t);
  }
  if (nums.length !== ops.length + 1) return null;
  const n2 = [nums[0]], o2 = [];
  for (let i = 0; i < ops.length; i++) {
    const op = ops[i], v = nums[i + 1];
    if (op === '×' || op === '*' || op === '÷' || op === '/') {
      const prev = n2.pop();
      if ((op === '÷' || op === '/') && v === 0) return null;
      n2.push(op === '×' || op === '*' ? prev * v : prev / v);
    } else { n2.push(v); o2.push(op); }
  }
  let acc = n2[0];
  for (let i = 0; i < o2.length; i++) acc = o2[i] === '+' ? acc + n2[i + 1] : acc - n2[i + 1];
  return acc;
}

const chainRe = /(\d[\d,\.]*(?:\s*[+\-×*÷/]\s*\d[\d,\.]*)+)\s*=\s*(\d[\d,\.]*)\s*([%٪])?/g;
const pctRe = /(\d[\d,\.]*)\s*[%٪]\s*(?:من|×)\s*(\d[\d,\.]*)\s*=\s*(\d[\d,\.]*)\s*([%٪])?/g;

const files = fs.readdirSync(dir).filter(f => f.endsWith('.js')).sort();
const rows = [];
let bad = 0;

for (const f of files) {
  const id = f.replace(/\.js$/, '');
  let lesson;
  try { lesson = loadLesson(path.join(dir, f)); } catch { bad++; continue; }
  for (const { field, text } of strings(lesson)) {
    const t = norm(text);
    const covered = [];
    for (const m of t.matchAll(pctRe)) {
      const a = num(m[1]), b = num(m[2]), stated = num(m[3]);
      if (![a, b, stated].every(Number.isFinite)) continue;
      const calc = a * b / 100;
      const tol = Math.max(0.01, Math.abs(stated) * 0.005);
      covered.push([m.index, m.index + m[0].length]);
      const good = Math.abs(calc - stated) <= tol;
      if (!good) bad++;
      rows.push({ id, field, expr: `${m[1]}% من ${m[2]} = ${m[3]}${m[4] || ''}`, calc: fmt(calc), stated: m[3], good });
    }
    for (const m of t.matchAll(chainRe)) {
      if (covered.some(([s, e]) => m.index >= s && m.index < e)) continue;
      const calc0 = evaluate(m[1]);
      if (calc0 === null || !Number.isFinite(calc0)) continue;
      const stated = num(m[2]);
      if (!Number.isFinite(stated)) continue;
      const pctShown = Boolean(m[3]) || t.slice(m.index + m[0].length, m.index + m[0].length + 2).includes('%');
      const calc = (pctShown && Math.abs(calc0) < 1 && Math.abs(stated) > 1) ? calc0 * 100 : calc0;
      const tol = Math.max(0.02, Math.abs(stated) * 0.005);
      const good = Math.abs(calc - stated) <= tol;
      if (!good) bad++;
      rows.push({ id, field, expr: `${m[1].trim()} = ${m[2]}${pctShown ? '%' : ''}`, calc: fmt(calc), stated: m[2], good });
    }
  }
}

rows.sort((a, b) => a.id.localeCompare(b.id) || a.field.localeCompare(b.field));

if (checkOnly) {
  console.log(`claims ${rows.length}, failing ${bad}`);
  process.exit(bad ? 1 : 0);
}

const today = new Date().toISOString().slice(0, 10);
const lines = [];
lines.push('# فهرس المعادلات والنتائج العددية في نصوص الدروس');
lines.push('');
lines.push(`> مُولَّد آليًا بتاريخ ${today} بالأمر \`node _checks/equations-index.mjs\`. لا يُحرَّر يدويًا: عدّل النص ثم أعد التوليد.`);
lines.push('');
lines.push('ما يغطيه هذا الفهرس وما لا يغطيه، بصراحة:');
lines.push('');
lines.push(`- **${rows.length}** نتيجة عددية مكتوبة صريحة في نصوص الدروس (معادلة أو نسبة) أعاد السكربت حسابها.`);
lines.push('- الحالة «مطابق» تعني أن الناتج المكتوب يطابق إعادة الحساب. وليست شهادة على أن الأرقام نفسها صحيحة في سياقها: قد تكون أرقامًا توضيحية من الأكاديمية لا من المصدر.');
lines.push('- كل رقم آخر في المحتوى (أسعار، مدد، إحصاءات منقولة عن مصدر، أعداد بنود) **ليس** داخل هذا الفهرس؛ الفهرس يغطي فقط ما يمكن تحليله كمعادلة.');
lines.push('- أرقام الأمثلة في المصادر الأجنبية تُذكر نقلًا عن المصدر وتحتاج تحققًا عند الاستعمال.');
lines.push('');
lines.push('| الدرس | الموضع في الدرس | المعادلة كما كُتبت | الناتج المُعاد حسابه | الحالة |');
lines.push('|---|---|---|---|---|');
for (const r of rows) {
  lines.push(`| ${r.id} | ${r.field} | ${r.expr.replace(/\|/g, '/')} | ${r.calc} | ${r.good ? 'مطابق' : 'يحتاج مراجعة'} |`);
}
lines.push('');
lines.push(`الإجمالي: ${rows.length} نتيجة عددية؛ منها ${rows.length - bad} مطابقة و${bad} تحتاج مراجعة.`);
fs.writeFileSync(outFile, lines.join('\n') + '\n', 'utf8');
console.log(`wrote ${outFile}: ${rows.length} claims, ${bad} failing, ${new Set(rows.map(r => r.id)).size} lessons`);

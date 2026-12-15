// figures.mjs — consistency check for numeric claims inside lesson text.
// Usage: node _checks/figures.mjs [--verbose]
// 1) Recomputes every explicit equation it can parse, including chained ones
//    ("900 - 250 - 200 = 450", "30 ÷ 100 × 100 = 30%", "50/300 = 16.67%").
// 2) Structural consistency: day <-> lesson-text pairing, coverage shape, quiz answer index.
// REVIEW lines are claims the parser could not confirm; a human decides whether the
// text is wrong or the pattern was not an equation. A zero REVIEW count means every
// parsed claim recomputed, not that every number in the content was verified.
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const dir = path.join(root, 'lesson-text');
const verbose = process.argv.includes('--verbose');

const AR = { '٠':'0','١':'1','٢':'2','٣':'3','٤':'4','٥':'5','٦':'6','٧':'7','٨':'8','٩':'9','٫':'.','٬':'' };
const norm = s => s.replace(/[٠-٩٫٬]/g, c => AR[c] ?? c).replace(/[−–—]/g, '-');
const num = s => Number(s.replace(/,/g, '').replace(/\.$/, ''));
const fmt = n => String(Math.round(n * 1000) / 1000);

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

// left-to-right evaluation with * and / before + and -
function evaluate(expr) {
  const tokens = expr.match(/(\d[\d,\.]*|[+\-×*÷/])/g);
  if (!tokens) return null;
  const nums = [], ops = [];
  for (const t of tokens) {
    if (/^\d/.test(t)) nums.push(num(t));
    else ops.push(t);
  }
  if (nums.length !== ops.length + 1) return null;
  // pass 1: × * ÷ /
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
let claims = 0, ok = 0, review = 0, lessonsTouched = 0;
const reviews = [];

for (const f of files) {
  const id = f.replace(/\.js$/, '');
  let lesson;
  try { lesson = loadLesson(path.join(dir, f)); }
  catch (e) { reviews.push({ id, field: '-', expr: 'PARSE ERROR: ' + e.message, why: 'unreadable lesson file' }); review++; continue; }
  let touched = false;
  for (const { field, text } of strings(lesson)) {
    const t = norm(text);
    const seen = [];
    const covered = [];
    for (const m of t.matchAll(pctRe)) {
      const a = num(m[1]), b = num(m[2]), stated = num(m[3]);
      if (![a, b, stated].every(Number.isFinite)) continue;
      const calc = a * b / 100;
      const tol = Math.max(0.01, Math.abs(stated) * 0.005);
      covered.push([m.index, m.index + m[0].length]);
      seen.push({ expr: `${m[1]}% من ${m[2]} = ${m[3]}${m[4] || ''}`, calc, stated,
                  good: Math.abs(calc - stated) <= tol,
                  ctx: t.slice(Math.max(0, m.index - 70), m.index + m[0].length + 40).replace(/\s+/g, ' ') });
    }
    for (const m of t.matchAll(chainRe)) {
      if (covered.some(([s, e]) => m.index >= s && m.index < e)) continue;
      const calc0 = evaluate(m[1]);
      if (calc0 === null || !Number.isFinite(calc0)) continue;
      const stated = num(m[2]);
      if (!Number.isFinite(stated)) continue;
      // "50/300 = 16.67%" states a percentage of a fractional result
      const pctShown = Boolean(m[3]) || t.slice(m.index + m[0].length, m.index + m[0].length + 2).includes('%');
      const calc = (pctShown && Math.abs(calc0) < 1 && Math.abs(stated) > 1) ? calc0 * 100 : calc0;
      const tol = Math.max(0.02, Math.abs(stated) * 0.005);
      seen.push({ expr: `${m[1].trim()} = ${m[2]}${pctShown ? '%' : ''}`, calc, stated,
                  good: Math.abs(calc - stated) <= tol,
                  ctx: t.slice(Math.max(0, m.index - 70), m.index + m[0].length + 40).replace(/\s+/g, ' ') });
    }
    for (const s of seen) {
      claims++; touched = true;
      if (s.good) { ok++; if (verbose) console.log(`OK      ${id} ${field}: ${s.expr}`); }
      else { review++; reviews.push({ id, field, expr: s.expr, why: `recomputed ${fmt(s.calc)}`, ctx: s.ctx }); }
    }
  }
  if (touched) lessonsTouched++;
}

const dataSrc = fs.readFileSync(path.join(root, 'data.js'), 'utf8');
const at = dataSrc.search(/=\s*\{/);
const data = JSON.parse(dataSrc.slice(dataSrc.indexOf('{', at)).trim().replace(/;$/, ''));
const dayIds = new Set((data.days || []).map(d => d.id));
const textIds = new Set(files.map(f => f.replace(/\.js$/, '')));
const struct = [];
for (const id of dayIds) if (!textIds.has(id)) struct.push(`day ${id} has no lesson-text entry`);
for (const id of textIds) if (!dayIds.has(id)) struct.push(`lesson-text ${id} has no day in data.js`);
const fitCount = {};
let withCoverage = 0, supplements = 0, badQuiz = 0;
for (const f of files) {
  const id = f.replace(/\.js$/, '');
  let lesson; try { lesson = loadLesson(path.join(dir, f)); } catch { continue; }
  const cov = lesson.coverage;
  if (cov) {
    withCoverage++;
    const fv = cov.fit ?? '(missing)';
    fitCount[fv] = (fitCount[fv] || 0) + 1;
    if (cov.fit === 'supplement') supplements++;
  }
  for (const [qi, q] of (lesson.quiz || []).entries()) {
    if (Array.isArray(q.options) && typeof q.answer === 'number' && (q.answer < 0 || q.answer >= q.options.length)) {
      badQuiz++; struct.push(`${id} quiz[${qi}] answer index ${q.answer} outside ${q.options.length} options`);
    }
  }
}

console.log('=== figures.mjs — numeric and structural consistency ===');
console.log(`lessons scanned: ${files.length}`);
console.log(`equations recomputed: ${claims} (in ${lessonsTouched} lessons) — OK ${ok}, REVIEW ${review}`);
if (reviews.length) {
  console.log('\n-- REVIEW (could not confirm; a human decides if the text or the parse is wrong) --');
  for (const r of reviews) console.log(`  ${r.id} ${r.field}: ${r.expr} → ${r.why}\n      ctx: …${r.ctx ?? ''}…`);
}
console.log('\n=== structural ===');
console.log(`days: ${dayIds.size}, lesson-text files: ${textIds.size}, with coverage: ${withCoverage}, supplement: ${supplements}`);
console.log('coverage.fit values: ' + JSON.stringify(fitCount));
if (struct.length) { console.log(`-- ${struct.length} structural issue(s) --`); for (const s of struct) console.log('  ' + s); }
else console.log('no structural issues: every day has lesson text and the reverse, quiz answer indexes in range');
console.log(`\nRESULT: ${struct.length} structural issue(s), ${review} claim(s) to review, ${ok} verified`);
process.exit(struct.length ? 1 : 0);

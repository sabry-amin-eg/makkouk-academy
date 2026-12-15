// muse-digest.mjs — build a compact Arabic review digest of chosen lessons,
// to hand to Muse (or any external reviewer) for a content review pass.
// Usage: node _checks/muse-digest.mjs D01 D18 D29 > /downloads/muse_batch1.md
import fs from 'node:fs';
import path from 'node:path';

const root = path.resolve(import.meta.dirname, '..');
const ids = process.argv.slice(2);
if (!ids.length) { console.error('usage: node _checks/muse-digest.mjs <lessonId> [more ids]'); process.exit(2); }

function loadLesson(id) {
  const src = fs.readFileSync(path.join(root, 'lesson-text', id + '.js'), 'utf8');
  let body = src.slice(src.indexOf('={') + 1).trim();
  if (body.endsWith(';')) body = body.slice(0, -1);
  return JSON.parse(body);
}
const dataSrc = fs.readFileSync(path.join(root, 'data.js'), 'utf8');
const at = dataSrc.search(/=\s*\{/);
const data = JSON.parse(dataSrc.slice(dataSrc.indexOf('{', at)).trim().replace(/;$/, ''));
const days = new Map((data.days || []).map(d => [d.id, d]));

const out = [];
out.push('# دفعة مراجعة محتوى — أكاديمية مكوك');
out.push('');
out.push('الرجاء مراجعة الدروس التالية مراجعة محتوى فقط (صحة المعلومة، وضوح الشرح العربي، ملاءمة التمرين، أي تعارض داخلي أو رقم لا يستقيم).');
out.push('لا تخترع مصادر، واذكر صريحًا حين لا تستطيع التحقق من معلومة.');
out.push('صيغة الرد المطلوبة لكل ملاحظة: `معرّف الدرس | الخطورة (عالية/متوسطة/منخفضة) | ما الخطأ | الإصلاح المقترح`، ثم سطر أخير بما لم تستطع التحقق منه.');
out.push('');

for (const id of ids) {
  const d = days.get(id) || {};
  const L = loadLesson(id);
  out.push(`## ${id} — ${d.title || ''}`);
  if (d.objective) out.push(`**الهدف:** ${d.objective}`);
  if (d.deliverable) out.push(`**المخرج:** ${d.deliverable}`);
  if (L.practice) {
    const cap = Number(process.env.PRACTICE_CAP || 0);
    let pr = L.practice;
    if (cap && pr.length > cap) pr = pr.slice(0, cap).trimEnd() + ' … (باقي النص محذوف للاختصار)';
    out.push(`**التطبيق العملي:** ${pr}`);
  }
  const cov = L.coverage;
  if (cov) {
    if (Array.isArray(cov.covers) && cov.covers.length) out.push(`**يغطي:** ${cov.covers.join('؛ ')}`);
    if (Array.isArray(cov.gaps) && cov.gaps.length) out.push(`**لا يغطي:** ${cov.gaps.join('؛ ')}`);
  }
  if (Array.isArray(L.fileLinks) && L.fileLinks.length) {
    out.push('**ملفات مرفقة ببطاقة الدرس:** ' + L.fileLinks.map(f => `${f.title} (${f.path})`).join('؛ '));
  }
  if (cov && cov.fit) out.push(`**تقييم التغطية (coverage.fit):** ${cov.fit}`);
  const qs = L.questions || [];
  if (qs.length) {
    out.push('');
    out.push('**أسئلة وإجابات مرجعية:**');
    for (const q of qs) {
      if (typeof q === 'string') { out.push(`- س: ${q}`); continue; }
      const text = q.question || q.text || '';
      const ref = q.reference || '';
      out.push(`- س: ${text}`);
      if (ref) out.push(`  ج: ${ref}`);
    }
  }
  const quiz = L.quiz || [];
  if (quiz.length) {
    out.push('');
    out.push('**اختبار قصير:**');
    for (const q of quiz) {
      if (!q || typeof q !== 'object') continue;
      const opts = (q.options || []).map((o, i) => `${'أبجد'[i] || i + 1}) ${o}`).join(' / ');
      out.push(`- ${q.q || q.question || q.text || ''}`);
      if (opts) out.push(`  الخيارات: ${opts}`);
      if (typeof q.answer === 'number' && q.options) out.push(`  الصحيح: ${'أبجد'[q.answer] || q.answer + 1}`);
      if (q.explanation) out.push(`  التفسير: ${q.explanation}`);
    }
  }
  out.push('');
}
out.push('---');
out.push(`عدد الدروس في هذه الدفعة: ${ids.length}`);
process.stdout.write(out.join('\n'));

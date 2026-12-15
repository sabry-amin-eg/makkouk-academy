import fs from 'fs';
import path from 'path';
const ROOT = path.resolve(new URL('..', import.meta.url).pathname);
let pass = 0, fail = 0; const fails = [];
const ok = (c, m) => { if (c) pass++; else { fail++; if (fails.length < 40) fails.push(m); } };

const read = (p) => fs.readFileSync(path.join(ROOT, p), 'utf8');
const D = JSON.parse(read('data.js').replace(/^\s*window\.MAKKOUK_DATA\s*=\s*/, '').replace(/;?\s*$/, ''));
ok(/^2\.\d+\.\d+$/.test(D.version || ''), 'data.version shape');
ok(Array.isArray(D.days) && D.days.length >= 438, 'days count fell below the 438 baseline: ' + (D.days || []).length);
const ids = new Set();
for (const d of D.days) {
  const t = `day ${d.id}`;
  ok(/^D\d{2,3}$/.test(d.id || ''), t + ' id');
  ok(!ids.has(d.id), t + ' duplicate id'); ids.add(d.id);
  ok(!!(d.title || '').trim(), t + ' title');
  ok(!!(d.objective || '').trim(), t + ' objective');
  ok(!!(d.track || '').trim(), t + ' track');
  ok(/^\d{4}-\d{2}-\d{2}$/.test(d.date || ''), t + ' date');
  ok(!!(d.deliverable || '').trim(), t + ' deliverable');
}

let lessons = 0, qObj = 0, qStr = 0, refs = 0, quiz = 0, cov = 0;
const lessonFiles = fs.readdirSync(path.join(ROOT, 'lesson-text')).filter(f => f.endsWith('.js'));
ok(lessonFiles.length === D.days.length, "lesson file count must equal lesson count in data.js: " + lessonFiles.length + " files vs " + D.days.length + " lessons");
for (const f of lessonFiles) {
  const id = f.replace('.js', '');
  const src = fs.readFileSync(path.join(ROOT, 'lesson-text', f), 'utf8');
  const m = src.match(/\["?(D\d+)"?\]\s*=\s*(\{[\s\S]*\})\s*;?\s*$/);
  ok(!!m, id + ' parse wrapper');
  if (!m) continue;
  ok(m[1] === id, id + ' wrapper id matches file name (got ' + m[1] + ')');
  let o; try { o = JSON.parse(m[2]); } catch (e) { ok(false, id + ' JSON'); continue; }
  lessons++;
  const qs = o.questions;
  if (Array.isArray(qs)) for (const q of qs) {
    if (typeof q === 'string') { qStr++; ok(q.trim().length > 5, id + ' string question empty'); continue; }
    qObj++;
    ok(!!(q.question || '').trim(), id + ' ' + (q.id || '?') + ' question text');
    if (typeof q.reference === 'string') { refs++; ok(q.reference.trim().length > 0, id + ' ' + (q.id || '?') + ' reference empty'); }
  }
  for (const q of (Array.isArray(o.quiz) ? o.quiz : [])) {
    quiz++;
    ok(Array.isArray(q.options) && q.options.length >= 2, id + ' quiz ' + (q.id || '?') + ' options');
    ok(Number.isInteger(q.answer) && q.answer >= 0 && q.answer < (q.options || []).length, id + ' quiz ' + (q.id || '?') + ' answer index');
    ok(!!(q.explanation || '').trim(), id + ' quiz ' + (q.id || '?') + ' explanation');
  }
  const c = o.coverage;
  if (c) {
    cov++;
    if (Array.isArray(c.sources)) {
      ok(c.sources.length > 0 || c.noExternalSource === true, id + ' coverage sources empty');
      if (c.noExternalSource === true) ok(c.sources.length === 0, id + ' noExternalSource but sources present');
      for (const s of c.sources) {
        ok(/^https:\/\//.test(s.u || ''), id + ' source url not https');
        ok(!!(s.t || '').trim(), id + ' source label empty');
      }
    }
    for (const b of (c.bridge || [])) ok(String(b).startsWith('من كتابة الأكاديمية'), id + ' bridge prefix');
    ok(!/\[https?:\/\//.test(JSON.stringify(c.covers || [])), id + ' url inside covers');
  }
}

const Traw = read('tracks.js').replace(/^\s*\/\*[\s\S]*?\*\//, '').replace(/^\s*(window|self)\.\w+\s*=\s*/, '').replace(/;?\s*$/, '');
let tracks; try { tracks = JSON.parse(Traw); } catch (e) { tracks = null; }
ok(!!tracks, 'tracks.js parses');
const arr = Array.isArray(tracks) ? tracks : (tracks && (tracks.tracks || (tracks.rings || []).flatMap(r => r.tracks || []))) || [];
ok(arr.length >= 18, 'tracks count >=18 got ' + arr.length);
const seen = new Map();
for (const tr of arr) {
  const list = tr.lessons || tr.days || tr.items || [];
  for (const it of list) {
    const id = typeof it === 'string' ? it : it.id;
    if (!id) continue;
    seen.set(id, (seen.get(id) || 0) + 1);
  }
}
const multi = [...seen.entries()].filter(([, n]) => n > 1);
ok(multi.length === 0, 'lesson in more than one track: ' + JSON.stringify(multi.slice(0, 5)));

const sw = read('service-worker.js');
const cacheName = (sw.match(/const CACHE='([^']+)'/) || [])[1] || '';
ok(/z\d+$/.test(cacheName), 'cache name versioned: ' + cacheName);
const coreM = sw.match(/const CORE=(\[[\s\S]*?\]);/);
ok(!!coreM, 'CORE list present');
if (coreM) {
  const core = JSON.parse(coreM[1]);
  let missing = [];
  for (const p of core) {
    const rel = p.replace(/^\.\//, '');
    if (!fs.existsSync(path.join(ROOT, rel))) missing.push(rel);
  }
  ok(missing.length === 0, 'CORE files missing on disk: ' + JSON.stringify(missing.slice(0, 6)) + ' (' + missing.length + ')');
}

const html = read('index.html');
const vCount = (html.match(new RegExp(D.version.replace(/\./g, '\\.'), 'g')) || []).length;
ok(vCount >= 1, 'index.html carries version');
const badPhone = new RegExp('2010' + '1550' + '0159' + '|\\+20\\s?101');
const scanFiles = ['index.html', 'app.js', 'data.js', 'tracks.js', 'service-worker.js'];
for (const f of scanFiles) ok(!badPhone.test(read(f)), 'personal phone in ' + f);
for (const f of lessonFiles) ok(!badPhone.test(fs.readFileSync(path.join(ROOT, 'lesson-text', f), 'utf8')), 'personal phone in lesson ' + f);

console.log(`lessons ${lessons} questions ${qObj} (refs ${refs}) stringQuestions ${qStr} quiz ${quiz} coverage ${cov}`);
console.log(`version ${D.version} cache ${cacheName} tracks ${arr.length}`);
console.log(`PASS ${pass} FAIL ${fail}`);
if (fail) { console.log('--- first failures'); fails.forEach(f => console.log('FAIL ' + f)); process.exit(1); }

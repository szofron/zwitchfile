const $ = i => document.getElementById(i);
const el = (t, p = {}, ...k) => { const e = Object.assign(document.createElement(t), p); e.append(...k); return e; };
const icon = n => { const s = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), u = document.createElementNS(s.namespaceURI, 'use'); u.setAttribute('href', '#i-' + n); s.append(u); return s; };
const ib = (n, label, fn, o = {}) => { const b = el('button', { className: 'ic', title: label, onclick: fn, ...o }, icon(n)); b.setAttribute('aria-label', label); return b; };
const mmss = t => `${Math.floor(t / 60)}:${String(Math.floor(t % 60)).padStart(2, '0')}`;
const seg = new Intl.Segmenter('th', { granularity: 'word' });
const MOVES = { auto: 'ซูมอัตโนมัติ', punch: 'ซูมกระแทก', in: 'ซูมเข้า', slow_in: 'ซูมเข้าช้า', slow_out: 'ซูมออก', outin: 'ออกแล้วเข้า', hold: 'นิ่ง' };
const phone = !['localhost', '127.0.0.1'].includes(location.hostname);
const PICK = phone ? 'แตะเลือกคลิป' : 'ลากวิดีโอมาวาง หรือกดเพื่อเลือกไฟล์';
let P = null, picked = [], cur = null, seq = false, timer, dirty = false, rendering = null;

function toast(m) { $('toast').textContent = m; $('toast').hidden = false; clearTimeout(toast.t); toast.t = setTimeout(() => $('toast').hidden = true, 7000); }
async function api(path, body) {
  let r;
  try { r = await fetch('/api/' + path, body === undefined ? {} : { method: 'POST', headers: { 'X-Clip': '1' }, body: JSON.stringify(body) }); }
  catch { throw Object.assign(Error(phone ? 'ติดต่อคอมไม่ได้ เช็กว่าโปรแกรมบนคอมและ Wi-Fi ยังเปิดอยู่' : 'ติดต่อโปรแกรมไม่ได้ เช็กว่าหน้าต่าง server ยังเปิดอยู่'), { net: true }); }
  if (r.status === 401) { dirty = false; location.reload(); }
  const d = await r.json(); if (!r.ok) throw Error(d.error); return d;
}
const safe = fn => async (...a) => { try { return await fn(...a); } catch (e) { toast(e.message); } };
function job(m, p) { $('job').hidden = m == null; $('jmsg').textContent = m || ''; $('jpct').textContent = p == null ? '' : p + '%'; if (p == null) $('jbar').removeAttribute('value'); else $('jbar').value = p; }
async function wait(id) {
  for (let miss = 0; ;) {
    let p; // มือถือพักจอหรือ Wi-Fi หลุดชั่วคราว งานบนคอมยังเดินต่อ
    try { p = await api('project?id=' + id); miss = 0; } catch (e) { if (!e.net || ++miss > 20) throw e; job('กำลังต่อใหม่ งานบนคอมยังทำต่อ', null); await new Promise(r => setTimeout(r, 1500)); continue; }
    const j = p.job;
    if (!j || !j.busy) { job(null); if (j && j.error) throw Error(j.error); return p; }
    job(j.msg, j.pct); await new Promise(r => setTimeout(r, 700));
  }
}

/* ---------- หน้าแรก ---------- */
function put(url, file, on) {
  return new Promise((ok, no) => {
    const x = new XMLHttpRequest(); x.open('POST', url); x.setRequestHeader('X-Clip', '1');
    x.upload.onprogress = e => on && on(Math.round(e.loaded / e.total * 100));
    x.onload = () => { let d = {}; try { d = JSON.parse(x.response); } catch {} x.status < 300 ? ok(d) : no(Error(d.error || 'อัปโหลดไม่สำเร็จ')); };
    x.onerror = () => no(Error('อัปโหลดไม่สำเร็จ')); x.send(file);
  });
}
function add(list) {
  const ok = [...list].filter(f => /\.(mp4|mov|webm|mkv|m4v)$/i.test(f.name));
  if (ok.length < list.length) toast('รับเฉพาะไฟล์วิดีโอ MP4, MOV, WEBM, MKV');
  picked = [...picked, ...ok].sort((a, b) => a.name.localeCompare(b.name, 'th', { numeric: true })); showFiles();
}
function showFiles() {
  $('files').querySelectorAll('video').forEach(v => URL.revokeObjectURL(v.src));
  $('files').replaceChildren(...picked.map((f, i) => el('div', { className: 'fcard' }, el('video', { src: URL.createObjectURL(f) + '#t=0.5', muted: true, preload: 'metadata' }),
    el('span', { textContent: `${i + 1}. ${f.name}`, title: f.name }), ib('x', 'เอาออก', () => { picked.splice(i, 1); showFiles(); }))));
  $('go').disabled = !picked.length; $('pick').textContent = picked.length ? `เลือกแล้ว ${picked.length} ไฟล์ กดเพื่อเพิ่ม` : PICK;
}
$('pick').textContent = PICK;
$('pick').onclick = () => $('file').click();
$('file').onchange = e => { add(e.target.files); e.target.value = ''; };
for (const t of ['dragover', 'dragleave', 'drop']) document.addEventListener(t, e => {
  e.preventDefault(); $('drop').classList.toggle('over', t === 'dragover'); if (t === 'drop' && !$('home').hidden && e.dataTransfer.files.length) add(e.dataTransfer.files);
});
$('go').onclick = safe(async () => {
  $('go').disabled = true;
  try {
    const p = await api('new', { name: picked[0].name.replace(/\.\w+$/, '') });
    for (const [i, f] of picked.entries()) await put(`/api/upload?id=${p.id}&name=${encodeURIComponent(f.name)}`, f, n => job(`นำเข้าไฟล์ ${i + 1}/${picked.length}`, n));
    await api('analyze', { id: p.id, limit: +$('oLimit').value, gap: +$('oGap').value, db: +$('oDb').value, transcribe: !!$('oTr').value });
    await wait(p.id); picked = []; showFiles(); location.hash = 'p/' + p.id;
  } finally { job(null); $('go').disabled = !picked.length; }
});
async function projects() {
  const L = await api('projects');
  $('projects').replaceChildren(...(L.length ? L.map(p => el('div', { className: 'proj' },
    el('button', { onclick: () => location.hash = 'p/' + p.id }, el('b', { textContent: p.name }), el('small', { textContent: `${new Date(p.at * 1000).toLocaleDateString('th')} · ${p.files} ไฟล์ · ${p.clips} คลิป` })),
    ib('trash', 'ลบโปรเจกต์', safe(async () => { if (confirm(`ลบ "${p.name}" และคลิปที่สร้างไว้ทั้งหมด? (ไฟล์ต้นฉบับของคุณไม่ถูกลบ)`)) { await api('delete', { id: p.id }); projects(); } })))) : [el('p', { className: 'empty', textContent: 'ยังไม่มีโปรเจกต์ ใส่วิดีโอด้านบนเพื่อเริ่ม' })]));
}

/* ---------- หน้าตัดต่อ ---------- */
const clips = () => [...new Set(P.segments.map(g => g.clip))];
const kept = c => P.segments.filter(g => g.keep && g.clip === c);
function renum() { let n = 0, last = null; const H = {}; for (const g of P.segments) { if (g.clip !== last) { last = g.clip; n++; if (P.hooks[last]) H[n] ??= P.hooks[last]; } g.clip = n; } P.hooks = H; }
function change(redraw) { dirty = true; clearTimeout(timer); timer = setTimeout(safe(flush), 600); redraw ? draw() : tline(); }
async function flush() {
  clearTimeout(timer); if (!dirty || !P) return; dirty = false;
  try { await api('segments', { id: P.id, hooks: P.hooks, segments: P.segments.map(g => ({ id: g.id, keep: g.keep, text: g.text, clip: g.clip, move: g.move, layout: g.layout, image: g.image, tokens: [...seg.segment(g.text)].map(s => s.segment) })) }); }
  catch (e) { dirty = true; throw e; }
}
function move(i, d) {
  const S = P.segments, j = i + d, a = S[i], b = S[j];
  if (a.clip !== b.clip) a.clip = b.clip; else [S[i], S[j]] = [b, a];
  renum(); change(true);
}
function split(i) { const c = P.segments[i].clip; P.segments.forEach((g, k) => { if (g.clip > c || g.clip === c && k >= i) g.clip++; }); const H = {}; for (const k in P.hooks) H[+k > c ? +k + 1 : k] = P.hooks[k]; P.hooks = H; change(true); }
function merge(c) { P.segments.forEach(g => { if (g.clip === c) g.clip = c - 1; }); renum(); change(true); }
function draw() {
  const out = []; let last = null;
  P.segments.forEach((g, i) => {
    if (g.clip !== last) {
      last = g.clip; const c = last, sm = el('small'); sm.dataset.len = c;
      const h = el('div', { className: 'ch' }, el('b', { textContent: 'คลิป ' + c }), sm, el('input', { value: P.hooks[c] || '', maxLength: 80, placeholder: 'ข้อความ Hook บนจอ 3 วิแรก (ไม่ใส่ก็ได้)', oninput: e => { P.hooks[c] = e.target.value; overlay(g); change(); } }));
      if (c > 1) h.append(el('button', { textContent: 'รวมกับคลิปก่อน', onclick: () => merge(c) })); out.push(h);
    }
    const ta = el('textarea', { value: g.text, rows: 1, maxLength: 600, placeholder: 'พิมพ์ซับของช่วงนี้', oninput: () => { g.text = ta.value.replace(/\n/g, ' '); if (!CSS.supports('field-sizing', 'content')) fit(ta); overlay(g); change(); }, onkeydown: e => { if (e.key === 'Enter') e.preventDefault(); }, onfocus: () => cue(g) });
    const row = el('div', { className: 'sg' + (g.keep ? '' : ' off') });
    const cb = el('input', { type: 'checkbox', checked: g.keep, onchange: () => { g.keep = cb.checked; g.why = ''; row.classList.toggle('off', !g.keep); row.querySelector('.why')?.remove(); change(); } }); cb.setAttribute('aria-label', 'เก็บประโยคนี้');
    const mv = el('select', { title: 'การซูม', onchange: () => { g.move = mv.value; change(); } }, ...Object.entries(MOVES).map(([v, t]) => el('option', { value: v, textContent: t }))); mv.value = g.move || 'auto';
    const body = el('div', {}, ta); if (g.why) body.append(el('div', { className: 'why', textContent: 'ตัดออก: ' + g.why }));
    if (g.image) {
      const ly = el('select', { onchange: () => { g.layout = ly.value; change(); } }, el('option', { value: 'card', textContent: 'การ์ด ยังเห็นหน้า' }), el('option', { value: 'full', textContent: 'เต็มจอ' })); ly.value = g.layout || 'card';
      body.append(el('div', { className: 'pic' }, el('img', { src: `/media/${P.id}/${g.image}`, alt: '' }), ly, ib('x', 'เอารูปออก', () => { delete g.image; change(true); })));
      if (g.e - g.s < 1.8) body.append(el('div', { className: 'why', textContent: 'ประโยคสั้นไป รูปอาจไม่ขึ้น' }));
    }
    row.dataset.id = g.id;
    row.append(cb, el('button', { className: 'tm', textContent: mmss(g.s), title: 'เล่นช่วงนี้', onclick: () => { seq = false; cue(g, true); } }), body, el('div', { className: 'tools' }, mv,
      ib('star', 'เน้นคำที่ลากคลุมไว้', () => {
        const a = ta.selectionStart, b = ta.selectionEnd; if (a === b) return toast('ลากคลุมคำที่อยากเน้นก่อน แล้วกดดาว');
        const s = ta.value.slice(a, b); ta.value = ta.value.slice(0, a) + (s.includes('*') ? s.replaceAll('*', '') : `*${s}*`) + ta.value.slice(b); g.text = ta.value; overlay(g); change();
      }, { onmousedown: e => e.preventDefault() }),
      ib('img', 'ใส่รูปแทรก', () => { const f = el('input', { type: 'file', accept: 'image/jpeg,image/png,image/webp' }); f.onchange = safe(async () => { if (!f.files[0]) return; await flush(); g.image = (await put(`/api/upload?id=${P.id}&seg=${g.id}&name=${encodeURIComponent(f.files[0].name)}`, f.files[0])).file; draw(); }); f.click(); }),
      ib('split', 'เริ่มคลิปใหม่ตรงนี้', () => split(i), { disabled: !i || P.segments[i - 1].clip !== g.clip }),
      ib('up', 'เลื่อนขึ้น', () => move(i, -1), { disabled: !i }), ib('down', 'เลื่อนลง', () => move(i, 1), { disabled: i === P.segments.length - 1 })));
    out.push(row);
  });
  $('segs').replaceChildren(...out); if (!CSS.supports('field-sizing', 'content')) document.querySelectorAll('.sg textarea').forEach(fit); tline(); now();
}
const fit = t => { t.style.height = 'auto'; t.style.height = t.scrollHeight + 2 + 'px'; };
function tline() {
  $('tl').replaceChildren(...P.segments.map(g => { const b = el('button', { className: g.keep ? 'keep' + (g.clip % 2 ? '' : ' alt') : '', title: `${mmss(g.s)} ${g.text}`, onclick: () => { seq = false; cue(g, true); document.querySelector(`.sg[data-id="${g.id}"]`)?.scrollIntoView({ block: 'center' }); } }); b.style.flex = Math.max(g.e - g.s, .2); b.setAttribute('aria-label', `ประโยคที่ ${mmss(g.s)}`); return b; }));
  document.querySelectorAll('[data-len]').forEach(s => s.textContent = mmss(kept(+s.dataset.len).reduce((a, g) => a + g.e - g.s + .3, 0)));
}
function overlay(g) {
  if (cur && g.id !== cur.id && g.clip !== cur.clip) return;
  if (!cur || cur.id === g.id) $('psub').replaceChildren(...g.text.split('*').map((t, i) => i % 2 ? el('em', { textContent: t }) : t));
  $('phook').textContent = P.hooks[g.clip] || '';
}
function now() { document.querySelectorAll('.sg').forEach(r => r.classList.toggle('now', !!cur && +r.dataset.id === cur.id)); }
function cue(g, play) {
  cur = g; overlay(g); now(); const v = $('vid'), url = `/media/${P.id}/${P.sources[g.src].file}`, go = () => { v.currentTime = g.s; if (play) v.play().catch(() => {}); };
  if (v.dataset.u !== url) { v.dataset.u = url; v.src = url; v.onloadedmetadata = go; if (play) v.play().catch(() => {}); } else go(); // Safari ต้องสั่งเล่นทันทีในจังหวะแตะ
  if (!play) v.pause();
  follow(g);
}
const faces = {};
async function follow(g) {
  const v = $('vid'); if ($('rFit').value !== 'face') { v.style.objectPosition = ''; return; }
  const k = P.id + g.id; faces[k] ??= api('face', { id: P.id, seg: g.id }).then(r => r.x, () => null);
  const x = await faces[k]; if (cur !== g || x == null || $('rFit').value !== 'face') return;
  const set = () => { const w = v.videoWidth / v.videoHeight, o = v.clientWidth / v.clientHeight; if (w > o) v.style.objectPosition = Math.min(Math.max((x * w - o / 2) / (w - o), 0), 1) * 100 + '% 50%'; };
  v.readyState ? set() : v.addEventListener('loadedmetadata', set, { once: true });
}
$('vid').onerror = () => { if (P) $('vhint').textContent = 'เบราว์เซอร์นี้เล่นไฟล์ดิบไม่ได้ แต่สร้างคลิปได้ตามปกติ'; };
(function tick() {
  const v = $('vid');
  if (P && cur && !v.paused && !v.seeking && v.currentTime >= cur.e) {
    const L = kept(cur.clip), n = seq && L[L.indexOf(cur) + 1]; if (n) cue(n, true); else { v.pause(); seq = false; }
  }
  $('playAll').textContent = seq && !v.paused ? 'หยุด' : 'เล่นคลิปนี้'; requestAnimationFrame(tick);
})();
$('playAll').onclick = () => { if (seq && !$('vid').paused) { seq = false; return $('vid').pause(); } const L = kept(cur ? cur.clip : 1); if (L.length) { seq = true; cue(L[0], true); } };
function frame() { const r = $('rRatio').value; $('phone').style.aspectRatio = r.replace(':', '/'); if (r === '16:9') $('phone').style.cssText += ';height:auto;width:100%'; else { $('phone').style.height = r === '1:1' ? '300px' : ''; $('phone').style.width = ''; } $('phone').classList.toggle('blur', $('rFit').value === 'blur'); if (cur) follow(cur); }
$('rRatio').onchange = $('rFit').onchange = frame;

function tab(o) { $('outs').hidden = !o; $('segs').hidden = o; $('tabOut').classList.toggle('on', o); $('tabSeg').classList.toggle('on', !o); }
$('tabSeg').onclick = () => tab(false); $('tabOut').onclick = () => tab(true);
function outs() {
  const L = Object.values(P.clips).sort((a, b) => a.clip - b.clip); $('tabOut').textContent = `คลิปที่ได้${L.length ? ` (${L.length})` : ''}`;
  $('outs').replaceChildren(...(L.length ? L.map(r => {
    const d = `/media/${P.id}/clip${r.clip}/`, nm = `${String(r.clip).padStart(2, '0')}_${(P.hooks[r.clip] || P.name).replace(/[\\/:*?"<>|]/g, ' ').trim()}_misterzxn`;
    const dl = (f, n, t, c = '') => el('a', { href: `${d}${f}?dl=${encodeURIComponent(n)}`, textContent: t, className: c, download: n });
    const b = el('div', {}, el('b', { textContent: `คลิป ${r.clip} · ${mmss(r.dur)}` }));
    if (r.sub) b.append(dl('sub.mp4', nm + '.mp4', 'บันทึกคลิป', 'yellow'), el('button', { textContent: 'เปลี่ยนซับ', onclick: () => styles(r.clip) }), dl('nosub.mp4', nm + '_nosub.mp4', 'แบบไม่มีซับ'), dl('subs.srt', nm + '.srt', 'SRT'));
    else b.append(el('button', { textContent: 'เลือกสไตล์ซับ', className: 'yellow', onclick: () => styles(r.clip) }), dl('nosub.mp4', nm + '_nosub.mp4', 'บันทึกแบบไม่มีซับ'));
    return el('div', { className: 'out' }, el('video', { src: `${d}${r.sub ? 'sub' : 'nosub'}.mp4?v=${r.ver}#t=0.1`, controls: true, playsInline: true, preload: 'metadata' }), b);
  }).concat(phone ? [el('p', { className: 'empty hint', textContent: 'ไอโฟน: กดบันทึก แล้วเปิดแอปไฟล์ > ดาวน์โหลด > แชร์ > บันทึกวิดีโอ คลิปจะไปอยู่ในแอปรูปภาพ' })] : []) : [el('p', { className: 'empty', textContent: 'ยังไม่มีคลิป เลือกประโยคให้พอใจ แล้วกด "สร้างคลิป"' })]));
}
$('render').onclick = safe(async () => {
  $('render').disabled = true; $('vid').pause();
  try { await flush(); await api('render', { id: P.id, ratio: $('rRatio').value, fit: $('rFit').value, zoom: !!$('rZoom').value, sfx: $('rSfx').value }); const p = await wait(P.id); P.clips = p.clips; outs(); tab(true); }
  finally { $('render').disabled = false; job(null); }
});
const styles = safe(async c => {
  await flush(); job('ทำภาพตัวอย่างซับ', null); let L; try { L = await api('previews', { id: P.id, clip: c }); } finally { job(null); }
  $('styles').replaceChildren(...L.map(s => el('button', { onclick: safe(async () => { $('dlg').close(); await api('burn', { id: P.id, clip: c, style: s.id }); try { P.clips = (await wait(P.id)).clips; outs(); } finally { job(null); } }) }, el('img', { src: `/media/${P.id}/clip${c}/pv_${s.id}.jpg?v=${Date.now()}`, alt: s.th }), el('span', { textContent: s.th }))));
  $('dlg').showModal();
});
$('dx').onclick = () => $('dlg').close();

/* ---------- เปิดในไอโฟน (สั่งได้จากคอมเท่านั้น) ---------- */
let lt;
function lanShow(d) {
  $('lanOff').hidden = d.on; $('lanInfo').hidden = !d.on; $('lanBtn').textContent = d.on ? 'มือถือ: เปิดอยู่' : 'เปิดในไอโฟน';
  clearTimeout(lt); if (!d.on) return;
  const L = $('lsel'), sig = d.addrs.map(a => a.url).join(); if (L.dataset.s !== sig) { L.dataset.s = sig; L.replaceChildren(...d.addrs.map((a, i) => el('option', { value: i, textContent: a.url }))); }
  const pick = () => { const a = d.addrs[L.value]; $('qr').src = a.qr; $('lurl').href = $('lurl').textContent = a.url; }; L.onchange = pick; pick();
  $('lalt').hidden = d.addrs.length < 2; $('pin').textContent = d.pin; $('ldev').textContent = d.devices ? `เข้าใช้แล้ว ${d.devices} ครั้ง` : 'รอมือถือเข้า';
  if ($('lan').open) lt = setTimeout(async () => { try { lanShow(await api('lan')); } catch {} }, 2500);
}
if (!phone) {
  $('lanBtn').hidden = false; api('lan').then(lanShow, () => {});
  $('lanBtn').onclick = safe(async () => { $('lan').showModal(); lanShow(await api('lan')); });
  $('lanOn').onclick = safe(async () => lanShow(await api('lan', { on: true }))); $('lanStop').onclick = safe(async () => lanShow(await api('lan', { on: false })));
}
$('lx').onclick = () => $('lan').close();

/* ---------- สลับหน้า ---------- */
const route = safe(async () => {
  const m = location.hash.match(/^#p\/([0-9a-f]{12})$/);
  try { await flush(); } catch (e) { toast('บันทึกการแก้ไขล่าสุดไม่ได้: ' + e.message); }
  $('vid').pause(); $('home').hidden = !!m; $('nav').hidden = !!m; $('editor').hidden = !m; cur = null; seq = false;
  if (!m) { P = null; dirty = false; await projects(); return; }
  scrollTo(0, 0); let p;
  try { p = await wait(m[1]); } catch (e) { toast(e.message); try { p = await api('project?id=' + m[1]); } catch { location.hash = ''; return; } }
  p.hooks ||= {}; P = p; $('pname').textContent = p.name; $('note').textContent = p.note; $('note').hidden = !p.note;
  frame(); draw(); outs(); tab(Object.keys(p.clips).length > 0); if (p.segments.length) cue(p.segments.find(g => g.keep) || p.segments[0]);
});
$('newBtn').onclick = () => { location.hash = ''; scrollTo(0, 0); };
addEventListener('hashchange', route); addEventListener('beforeunload', e => { if (dirty) { safe(flush)(); e.preventDefault(); } });
route();

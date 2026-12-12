/* house-render-pipeline 演示稿交互。全部数据来自页内嵌的 JSON，无外部请求。 */
(() => {
  'use strict';
  const D = JSON.parse(document.getElementById('hrp-data').textContent);
  const $ = (s, r = document) => r.querySelector(s);
  const $$ = (s, r = document) => Array.from(r.querySelectorAll(s));
  const SVG = 'http://www.w3.org/2000/svg';
  const reduced = window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  const clamp = (v, lo, hi) => Math.min(hi, Math.max(lo, v));
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
  const fmt = (v) => typeof v === 'number' ? (Number.isInteger(v) ? String(v) : String(+v.toFixed(3))) : JSON.stringify(v);
  const el = (tag, cls, html) => { const n = document.createElement(tag); if (cls) n.className = cls; if (html !== undefined) n.innerHTML = html; return n; };

  /* ---------- 进场、导航、灯箱 ---------- */
  const seen = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { e.target.classList.add('in'); seen.unobserve(e.target); } }), { threshold: 0.1 });
  $$('.rv').forEach((n) => seen.observe(n));
  const drawn = new IntersectionObserver((es) => es.forEach((e) => e.target.classList.toggle('drawn', e.isIntersecting)), { threshold: 0.25 });
  $$('[data-draw]').forEach((n) => drawn.observe(n));
  const nav = new IntersectionObserver((es) => es.forEach((e) => {
    if (e.isIntersecting) $$('.rail-list a').forEach((a) => a.classList.toggle('on', a.getAttribute('href') === '#' + e.target.id));
  }), { rootMargin: '-45% 0px -50% 0px' });
  $$('main header, main section').forEach((s) => nav.observe(s));

  const lb = $('#lb');
  const zoom = (src, caption) => { $('img', lb).src = src; $('p', lb).textContent = caption || ''; lb.classList.add('on'); };
  lb.addEventListener('click', () => { lb.classList.remove('on'); $('img', lb).removeAttribute('src'); });
  addEventListener('keydown', (e) => { if (e.key === 'Escape') lb.click(); });

  /* ---------- 封面：数字与对图滑块 ---------- */
  const chain = $('#chain');
  D.chain.forEach((c) => chain.appendChild(el('div', '', `<b data-n="${c.n}">0</b><i>${c.u}</i><small>${c.label}</small>`)));
  function countUp(node) {
    const target = parseFloat(node.dataset.n), decimals = node.dataset.n.includes('.') ? 2 : 0, t0 = performance.now(), dur = reduced ? 0 : 1400;
    const tick = (t) => { const p = dur ? clamp((t - t0) / dur, 0, 1) : 1, eased = 1 - Math.pow(1 - p, 3); node.textContent = (target * eased).toFixed(decimals); if (p < 1) requestAnimationFrame(tick); };
    requestAnimationFrame(tick);
  }
  const chainOnce = new IntersectionObserver((es) => es.forEach((e) => { if (e.isIntersecting) { $$('b', chain).forEach(countUp); chainOnce.disconnect(); } }), { threshold: 0.4 });
  chainOnce.observe(chain);

  function compare(root) {
    const set = (clientX) => {
      const r = root.getBoundingClientRect(), p = clamp(((clientX - r.left) / r.width) * 100, 4, 96);
      root.style.setProperty('--x', p + '%');
      $('.cmp-tag.l', root).classList.toggle('on', p < 50);
      $('.cmp-tag.r', root).classList.toggle('on', p >= 50);
    };
    let dragging = false;
    root.addEventListener('pointerdown', (e) => { dragging = true; root.setPointerCapture(e.pointerId); set(e.clientX); });
    root.addEventListener('pointermove', (e) => { if (dragging) set(e.clientX); });
    ['pointerup', 'pointercancel'].forEach((type) => root.addEventListener(type, () => { dragging = false; }));
  }

  const heroRender = D.stills.south, heroSheet = D.hero;
  if (heroRender && heroRender.src) $('#hero-base').src = heroRender.src;
  if (heroSheet) $('#hero-sheet').src = heroSheet;
  compare($('#hero-cmp'));

  /* ---------- 01 图纸 ---------- */
  const strip = $('#drawings');
  D.drawings.forEach((d) => {
    const fig = el('figure', '', `<div class="sheet"><img src="${d.src}" alt="${esc(d.title)}" loading="lazy"></div><figcaption><b>${esc(d.title)}</b><span>${d.code} · ${d.scale}</span></figcaption>`);
    fig.addEventListener('click', () => zoom(d.src, `${d.title} · ${d.code} · ${d.scale} · 图签已裁除`));
    strip.appendChild(fig);
  });

  /* ---------- 02 数据 ---------- */
  function highlight(text) {
    return esc(text).replace(/("[^"]*")(\s*:)?|(-?\d+\.?\d*(?:e[-+]?\d+)?)|\b(true|false|null)\b/g, (m, str, colon, num, word) => {
      if (str) return colon ? `<span class="k">${str}</span>${colon}` : `<span class="s">${str}</span>`;
      if (num) return `<span class="n">${num}</span>`;
      return `<span class="b">${word}</span>`;
    });
  }
  const fileTabs = $('#file-tabs');
  Object.keys(D.files).forEach((name, i) => {
    const b = el('button', '', `<i>${String(i + 1).padStart(2, '0')}</i>${name}`);
    b.setAttribute('role', 'tab');
    b.addEventListener('click', () => showFile(name));
    fileTabs.appendChild(b);
  });
  function showFile(name) {
    const f = D.files[name];
    $$('button', fileTabs).forEach((b) => b.classList.toggle('on', b.textContent.includes(name)));
    $('#file-name').textContent = `data/${name}`;
    $('#file-meta').textContent = `${f.lines} 行 · ${(f.bytes / 1024).toFixed(1)} KB · 结构预览`;
    $('#file-body').innerHTML = highlight(f.text);
  }
  showFile('house.json');

  (function drawPlan() {
    const svg = $('#plan-svg'), house = D.house, p = D.plans.F1, S = 100, W = house.W * S, DEPTH = house.ZS_OUT * S, MIN_LABEL = 24, LABEL_GAP = 20;
    const left = -190, top = -235, t = house.T_EXT * S, half = t / 2;
    svg.setAttribute('viewBox', `${left} ${top} ${W - left + 300} ${DEPTH - top + 250}`);
    const add = (tag, attrs, cls, i) => {
      const n = document.createElementNS(SVG, tag);
      Object.entries(attrs).forEach(([k, v]) => n.setAttribute(k, v));
      n.setAttribute('class', cls);
      if (i !== undefined) n.style.setProperty('--i', i);
      svg.appendChild(n);
      return n;
    };
    const rect = (x0, z0, x1, z1, cls, i) => add('rect', { x: x0 * S, y: z0 * S, width: (x1 - x0) * S, height: (z1 - z0) * S }, cls, i);
    p.rooms.forEach((r) => rect(r.rect[0], r.rect[1], r.rect[2], r.rect[3], 'room'));
    let i = 0;
    const shell = [[0, house.ZN - 0.185, house.W, house.ZN + 0.185], [0, house.ZS - 0.185, house.MID_X0, house.ZS + 0.185],
      [house.MID_X0, house.ZSA - 0.185, house.MID_X1, house.ZSA + 0.185], [house.MID_X1, house.ZSP - 0.12, house.W, house.ZSP + 0.12],
      [house.XW - 0.185, 0, house.XW + 0.185, house.ZSA], [house.XE - 0.185, 0, house.XE + 0.185, house.ZSA]];
    shell.forEach((r) => rect(r[0], r[1], r[2], r[3], 'wall', i++));
    p.walls.forEach((w) => rect(w[0], w[1], w[2], w[3], 'wall', i++));
    house.bow.forEach((f) => add('polyline', { points: `${f[0][0] * S},${f[0][1] * S} ${f[1][0] * S},${f[1][1] * S}` }, 'wall poly', i++));
    let g = 0;
    const glass = (x, z, w, h) => add('rect', { x, y: z, width: w, height: h }, 'glass', g++);
    Object.entries(house.openings).forEach(([key, ops]) => {
      if (!key.startsWith('f1')) return;
      const side = key.split('_')[1];
      ops.forEach((op) => {
        if (side === 'n') glass(op.at * S, house.ZN * S - 20, op.w * S, 40);
        else if (side === 'sw') glass(op.at * S, house.ZS * S - 20, op.w * S, 40);
        else if (side === 'sp') glass((house.MID_X1 + op.at) * S, house.ZSP * S - 20, op.w * S, 40);
        else glass((side === 'w' ? house.XW : house.XE) * S - 20, op.at * S, 40, op.w * S);
      });
    });
    p.rooms.forEach((r) => {
      const w = (r.rect[2] - r.rect[0]) * S, h = (r.rect[3] - r.rect[1]) * S, size = Math.min(36, (w - LABEL_GAP) / r.name.length, h * 0.5);
      if (size < MIN_LABEL) return;
      const text = add('text', { x: (r.rect[0] + r.rect[2]) / 2 * S, y: (r.rect[1] + r.rect[3]) / 2 * S, 'text-anchor': 'middle', 'dominant-baseline': 'middle', 'font-size': size.toFixed(1) }, 'label');
      text.textContent = r.name;
    });
    const tick = (x, y) => `M${x - 18} ${y + 18}L${x + 18} ${y - 18}`;
    const mm = (v) => String(Math.round(v * 1000));
    const dimY = DEPTH + 170, dimX = W + 170;
    add('path', { d: `M0 ${DEPTH + 30}V${dimY + 30}M${W} ${DEPTH - 60}V${dimY + 30}M0 ${dimY}H${W}${tick(0, dimY)}${tick(W, dimY)}` }, 'dimline');
    add('text', { x: W / 2, y: dimY - 12, 'text-anchor': 'middle' }, 'dimtxt').textContent = mm(house.W);
    add('path', { d: `M${W + 30} 0H${dimX + 30}M0 ${DEPTH}H${dimX + 30}M${dimX} 0V${DEPTH}${tick(dimX, 0)}${tick(dimX, DEPTH)}` }, 'dimline');
    add('text', { x: dimX + 34, y: DEPTH / 2, 'text-anchor': 'middle', transform: `rotate(-90 ${dimX + 34} ${DEPTH / 2})` }, 'dimtxt').textContent = mm(house.ZS_OUT);
    D.axes.x.forEach((x, k) => {
      add('line', { x1: x * S, y1: top + 104, x2: x * S, y2: DEPTH + 60 }, 'grid');
      add('circle', { cx: x * S, cy: top + 50, r: 48 }, 'axis');
      add('text', { x: x * S, y: top + 66, 'text-anchor': 'middle' }, 'axtxt').textContent = D.axes.x_labels[k];
    });
    D.axes.z.forEach((z, k) => {
      add('line', { x1: left + 104, y1: z * S, x2: W + 60, y2: z * S }, 'grid');
      add('circle', { cx: left + 50, cy: z * S, r: 48 }, 'axis');
      add('text', { x: left + 50, y: z * S + 16, 'text-anchor': 'middle' }, 'axtxt').textContent = D.axes.z_labels[k];
    });
  })();

  const levels = $('#levels');
  D.levels.forEach((l, i) => {
    levels.appendChild(el('div', 'tick', `${l.y.toFixed(3)} <span style="color:var(--ink-3)">${esc(l.label)}</span>`));
    const bar = el('div', 'bar' + (l.y === 8.9 ? ' hi' : ''));
    bar.style.width = `${clamp((Math.max(l.y, 0) / 9.35) * 100, 3, 100)}%`;
    bar.style.setProperty('--i', i);
    levels.appendChild(bar);
  });

  /* ---------- 03 白模 ---------- */
  (function white() {
    const root = $('#wm'), canvas = $('canvas', root), ctx = canvas.getContext('2d'), model = D.white;
    const CENTER = [D.house.W / 2, 4.1, 5.6];
    const STYLE = { shell: ['#f8f5ee', '外墙'], glass: ['#1e5ea8', '洞口（示意）'], int: ['#e6dfcf', '内墙'], floor: ['#dccbab', '地面'],
      furn: ['#cfae83', '家具 · 楼梯'], slab: ['#f0eadc', '楼板 · 勒脚'], band: ['#f3efe6', '通风阁楼带'], eave: ['#fbfaf6', '挑檐板'], roof: ['#8f99a8', '屋面'] };
    const visible = Object.fromEntries(Object.keys(STYLE).map((k) => [k, true]));
    const FACES = [[0, 1, 3, 2], [4, 6, 7, 5], [0, 4, 5, 1], [2, 3, 7, 6], [0, 2, 6, 4], [1, 5, 7, 3]];
    const LIGHT = (() => { const v = [-0.45, 0.85, 0.35], n = Math.hypot(...v); return v.map((x) => x / n); })();
    const sub = (a, b) => a.map((x, i) => x - b[i]);
    const dot = (a, b) => a.reduce((s, x, i) => s + x * b[i], 0);
    const cross = (a, b) => [a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0]];
    let yaw = -0.7, pitch = 0.5, dist = 38, spin = !reduced, inView = false, last = 0, drag = null;

    const rot = (v) => {
      const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
      const x = v[0] * cy - v[2] * sy, z = v[0] * sy + v[2] * cy;
      return [x, v[1] * cp - z * sp, v[1] * sp + z * cp];
    };
    const tint = (hex, k) => [1, 3, 5].map((i) => Math.round(parseInt(hex.slice(i, i + 2), 16) * k));
    function faces() {
      const out = [];
      model.boxes.forEach((b) => {
        if (!visible[b[6]]) return;
        const cx = (b[0] + b[3]) / 2, cz = (b[2] + b[5]) / 2, cb = Math.cos(b[7]), sb = Math.sin(b[7]);
        const vs = [];
        for (let i = 0; i < 8; i++) {
          const x = i & 1 ? b[3] : b[0], y = i & 2 ? b[4] : b[1], z = i & 4 ? b[5] : b[2];
          vs.push([cx + (x - cx) * cb - (z - cz) * sb, y, cz + (x - cx) * sb + (z - cz) * cb]);
        }
        const center = [cx, (b[1] + b[4]) / 2, cz], projected = vs.map((v) => rot(sub(v, CENTER)));
        FACES.forEach((f) => {
          const [p0, p1, p2] = f.map((i) => vs[i]);
          let n = cross(sub(p1, p0), sub(p2, p0));
          const fc = [(p0[0] + p1[0] + p2[0]) / 3, (p0[1] + p1[1] + p2[1]) / 3, (p0[2] + p1[2] + p2[2]) / 3];
          if (dot(n, sub(fc, center)) < 0) n = n.map((x) => -x);
          const len = Math.hypot(...n) || 1;
          n = n.map((x) => x / len);
          if (rot(n)[2] >= 0) return;
          out.push({ pts: f.map((i) => projected[i]), z: f.reduce((s, i) => s + projected[i][2], 0) / 4, g: b[6], n });
        });
      });
      if (visible.roof) model.roof.forEach((poly) => {
        const [a, b, c] = poly;
        let n = cross(sub(b, a), sub(c, a));
        const len = Math.hypot(...n) || 1;
        n = n.map((x) => x / len);
        const projected = poly.map((v) => rot(sub(v, CENTER)));
        out.push({ pts: projected, z: projected.reduce((s, v) => s + v[2], 0) / projected.length, g: 'roof', n });
      });
      return out.sort((p, q) => q.z - p.z);
    }
    function draw() {
      const w = canvas.width, h = canvas.height, f = h * 2.5;
      ctx.clearRect(0, 0, w, h);
      faces().forEach((face) => {
        const lit = Math.abs(dot(face.n, LIGHT)), shade = 0.7 + 0.3 * lit;
        const [r, g, b] = face.g === 'roof' || face.g === 'glass' ? tint(STYLE[face.g][0], 1) : tint(STYLE[face.g][0], shade);
        ctx.beginPath();
        face.pts.forEach((p, i) => { const s = f / (dist + p[2]); const x = w / 2 + p[0] * s, y = h / 2 - p[1] * s; if (i) ctx.lineTo(x, y); else ctx.moveTo(x, y); });
        ctx.closePath();
        ctx.fillStyle = face.g === 'glass' ? 'rgba(30,94,168,.82)' : `rgb(${r},${g},${b})`;
        ctx.fill();
        ctx.strokeStyle = 'rgba(21,24,28,.34)';
        ctx.lineWidth = Math.max(0.5, w / 1500);
        ctx.stroke();
      });
    }
    const resize = () => {
      const dpr = Math.min(2, window.devicePixelRatio || 1);
      canvas.width = root.clientWidth * dpr;
      canvas.height = root.clientHeight * dpr;
      draw();
    };
    const loop = (t) => {
      if (spin && !drag && inView && !reduced) { yaw += Math.min(t - last, 50) * 0.00028; draw(); }
      last = t;
      requestAnimationFrame(loop);
    };
    new IntersectionObserver((es) => es.forEach((e) => { inView = e.isIntersecting; })).observe(root);
    root.addEventListener('pointerdown', (e) => { drag = [e.clientX, e.clientY]; root.setPointerCapture(e.pointerId); });
    root.addEventListener('pointermove', (e) => {
      if (!drag) return;
      yaw += (e.clientX - drag[0]) * 0.008;
      pitch = clamp(pitch + (e.clientY - drag[1]) * 0.006, 0.06, 1.35);
      drag = [e.clientX, e.clientY];
      draw();
    });
    ['pointerup', 'pointercancel'].forEach((type) => root.addEventListener(type, () => { drag = null; }));
    root.addEventListener('wheel', (e) => { e.preventDefault(); dist = clamp(dist - e.deltaY * 0.03, 22, 70); draw(); }, { passive: false });
    const btns = $('#wm-btns');
    const button = (label, initial, toggle) => {
      const b = el('button', 'btn' + (initial ? ' on' : ''), label);
      b.setAttribute('aria-pressed', String(initial));
      b.addEventListener('click', () => { const on = !b.classList.contains('on'); b.classList.toggle('on', on); b.setAttribute('aria-pressed', String(on)); toggle(on); draw(); });
      btns.appendChild(b);
    };
    Object.keys(STYLE).forEach((k) => button(STYLE[k][1], true, (on) => { visible[k] = on; }));
    const spinBtn = el('button', 'btn' + (spin ? ' on' : ''), '自动旋转');
    spinBtn.setAttribute('aria-pressed', String(spin));
    spinBtn.addEventListener('click', () => { spin = !spin; spinBtn.classList.toggle('on', spin); spinBtn.setAttribute('aria-pressed', String(spin)); });
    btns.appendChild(spinBtn);
    $('#wm-legend').innerHTML = Object.values(STYLE).map(([color, label]) => `<span><i style="background:${color}"></i>${label}</span>`).join('');
    $('#wm-count').textContent = model.boxes.length;
    new ResizeObserver(resize).observe(root);
    resize();
    requestAnimationFrame(loop);
  })();

  const passed = D.audit.checks.filter((c) => c.pass).length, equiv = D.equiv || {};
  const stat = (items) => items.map(([value, label]) => `<div><b>${value}</b><small>${label}</small></div>`).join('');
  $('#model-stat').innerHTML = stat([[D.white.boxes.length, '浏览器白模构件（与 Blender 同数据）'], [D.audit.objects, 'Blender 场景对象'], [`${equiv.identical ? equiv.pipeline_objects : '—'} / ${equiv.legacy_objects || '—'}`, '外壳对象与旧脚本包围盒逐一相同']]);
  $('#audit-stat').innerHTML = stat([[`${passed} / ${D.audit.checks.length}`, '场景实测断言通过'], [equiv.identical ? 'IDENTICAL' : '—', '新旧脚本逐对象等价校验'], [D.tests || '—', 'pytest']]);
  $('#audit-count').textContent = D.audit.checks.length;
  const num = (v) => Number.isInteger(v) ? String(v) : v.toFixed(3);
  const show = (v) => typeof v === 'number' ? num(v) : Array.isArray(v) ? `[${v.map(show).join(', ')}]`
    : v && typeof v === 'object' ? Object.entries(v).sort(([a], [b]) => a.localeCompare(b)).map(([k, n]) => `${k}×${num(n)}`).join(' ') : String(v ?? '—');
  $('#vs-count').textContent = D.audit.checks.length;
  const auditBody = $('#audit-table tbody');
  D.audit.checks.forEach((c, i) => {
    const tr = el('tr', '', `<td>${esc(c.name)}</td><td>${esc(show(c.expected))}</td><td>${esc(show(c.measured))}</td><td><span class="stamp ${c.pass ? 'ok' : 'bad'}">${c.pass ? 'PASS' : 'FAIL'}</span></td>`);
    tr.style.setProperty('--i', i);
    auditBody.appendChild(tr);
  });

  /* ---------- 05 渲染 ---------- */
  const spp = { draft: 32, preview: 96, final: 256 }[D.quality] || 96;
  const stillMeta = () => `${D.still_size[0]}×${D.still_size[1]} · Cycles ${spp} spp + OIDN`;
  const fade = $('#fade'), range = $('input', fade), PAIRS = [['south', 'night_south', '南立面'], ['southeast', 'night_se', '东南人视角'], ['aerial', 'night_aerial', '西南鸟瞰']];
  const fadeTabs = $('#fade-tabs');
  let fadeKey = PAIRS[0], fadeAnim = 0;
  function setFade(value) {
    range.value = value;
    fade.style.setProperty('--n', value / 100);
    $('#fade-readout').textContent = value < 1 ? '日景' : value > 99 ? '夜景' : `日转夜 ${Math.round(value)}%`;
  }
  function showPair(pair) {
    fadeKey = pair;
    const day = D.stills[pair[0]], night = D.stills[pair[1]];
    $('.day', fade).src = day.src;
    $('.night', fade).src = night.src;
    $$('button[data-pair]', fadeTabs).forEach((b) => b.classList.toggle('on', b.dataset.pair === pair[0]));
    $('#fade-label').textContent = `${day.label} · 日 / 夜同机位`;
    $('#fade-meta').textContent = `${stillMeta()} · ${day.seconds || '—'} s / ${night.seconds || '—'} s`;
    setFade(0);
  }
  $('#still-meta').textContent = stillMeta();
  PAIRS.forEach((pair, i) => {
    const b = el('button', '', `<i>${String(i + 1).padStart(2, '0')}</i>${pair[2]}`);
    b.dataset.pair = pair[0];
    b.addEventListener('click', () => { cancelAnimationFrame(fadeAnim); showPair(pair); });
    fadeTabs.appendChild(b);
  });
  const playBtn = el('button', 'btn', '▶ 日转夜');
  playBtn.addEventListener('click', () => {
    const t0 = performance.now(), from = 100 - Number(range.value) % 101, period = 9000;
    const step = (t) => { const p = ((t - t0) / period + from / 100) % 2; setFade(p < 1 ? p * 100 : (2 - p) * 100); fadeAnim = requestAnimationFrame(step); };
    cancelAnimationFrame(fadeAnim);
    if (playBtn.classList.toggle('on')) step(t0);
  });
  fadeTabs.appendChild(playBtn);
  range.addEventListener('input', () => { cancelAnimationFrame(fadeAnim); setFade(Number(range.value)); });
  if (D.stills[PAIRS[0][0]].src) showPair(PAIRS[0]);

  const planTabs = $('#plan-tabs'), planbox = $('#planbox');
  let planLevel = 'F1';
  const toPercent = (level, x, z) => {
    const p = D.plans[level], half = p.span / 2;
    return [((x - (p.cx - half)) / p.span) * 100, (((p.cz + half) - z) / p.span) * 100];
  };
  function showPlan(level) {
    planLevel = level;
    $('img', planbox).src = D.plans[level].src;
    $$('.tag', planbox).forEach((n) => n.remove());
    D.plans[level].rooms.forEach((r) => {
      const [left, top] = toPercent(level, (r.rect[0] + r.rect[2]) / 2, (r.rect[1] + r.rect[3]) / 2);
      const tag = el('span', 'tag', esc(r.name));
      tag.style.left = `${left}%`;
      tag.style.top = `${top}%`;
      $('.tags', planbox).appendChild(tag);
    });
    $$('button[data-level]', planTabs).forEach((b) => b.classList.toggle('on', b.dataset.level === level));
  }
  ['F1', 'F2'].forEach((level, i) => {
    const b = el('button', '', `<i>${String(i + 1).padStart(2, '0')}</i>${level === 'F1' ? '一层' : '二层'}`);
    b.dataset.level = level;
    b.addEventListener('click', () => showPlan(level));
    planTabs.appendChild(b);
  });
  $('#plan-labels').addEventListener('click', (e) => { e.currentTarget.classList.toggle('on'); planbox.classList.toggle('labeled'); });
  if (D.plans.F1.src) showPlan('F1');

  const gal = $('#gal');
  ['int_hall', 'int_dining', 'int_study', 'int_bed_se'].forEach((key) => {
    const s = D.stills[key];
    if (!s || !s.src) return;
    const fig = el('figure', '', `<img src="${s.src}" alt="${esc(s.label)}" loading="lazy"><figcaption><span>${esc(s.label)}</span><span>${s.seconds || '—'} s</span></figcaption>`);
    fig.addEventListener('click', () => zoom(s.src, `${s.label} · 1920×1200 · Cycles`));
    gal.appendChild(fig);
  });

  /* ---------- 06 视频 ---------- */
  const chaikin = (pts) => { for (let k = 0; k < 2; k++) { const out = [pts[0]]; pts.slice(1).forEach((b, i) => { const a = pts[i]; out.push([a[0] * 0.75 + b[0] * 0.25, a[1] * 0.75 + b[1] * 0.25], [a[0] * 0.25 + b[0] * 0.75, a[1] * 0.25 + b[1] * 0.75]); }); out.push(pts[pts.length - 1]); pts = out; } return pts; };
  const walkPts = chaikin(D.walk.path.map((p) => [p[0], p[1]]));
  const cum = [0];
  walkPts.slice(1).forEach((p, i) => cum.push(cum[i] + Math.hypot(p[0] - walkPts[i][0], p[1] - walkPts[i][1])));
  function walkAt(t) {
    const s = t * t * (3 - 2 * t) * cum[cum.length - 1], i = clamp(cum.findIndex((c) => c >= s) - 1, 0, cum.length - 2), span = cum[i + 1] - cum[i] || 1;
    const k = (s - cum[i]) / span;
    return [walkPts[i][0] + (walkPts[i + 1][0] - walkPts[i][0]) * k, walkPts[i][1] + (walkPts[i + 1][1] - walkPts[i][1]) * k];
  }
  const orbitBlock = $('#v-orbit'), walkBlock = $('#v-walk');
  function mount(root, key, side, caption, onFrame) {
    const v = D.videos[key];
    if (!v || !v.src) { root.innerHTML = '<div style="padding:36px;text-align:center;color:rgba(244,241,233,.6)">视频尚未渲染 · 跑 <code>python3 src/pipeline.py --stages video</code></div>'; return; }
    root.innerHTML = `<div><video src="${v.src}" poster="${v.poster || ''}" controls loop muted playsinline preload="metadata"></video><div class="cap"><b>${esc(v.label || caption)}</b><span>${v.size.join('×')} · ${v.frames} 帧 / ${v.fps} fps · H.264</span></div></div><div class="side">${side}</div>`;
    const video = $('video', root);
    const tick = () => { if (!video.paused && video.duration) onFrame(video.currentTime / video.duration); requestAnimationFrame(tick); };
    video.addEventListener('play', () => requestAnimationFrame(tick));
  }
  const compass = `<svg class="compass" viewBox="0 0 240 240" aria-hidden="true">
    <rect class="house" x="${120 - 6.95 * 7.6}" y="${120 - 6.775 * 7.6}" width="${13.9 * 7.6}" height="${13.55 * 7.6}"/>
    <circle cx="120" cy="120" r="86"/><circle class="ring2" cx="120" cy="120" r="100"/>
    <text x="120" y="16">北</text><text x="120" y="234">南</text><text x="232" y="124">东</text><text x="9" y="124">西</text>
    <circle class="dot" cx="120" cy="206" r="6"/></svg>
    <div class="cap" style="margin-top:0"><b>环拍方位</b><span>自正南起 · 逆时针</span></div>`;
  const walkPath = walkPts.map((p) => toPercent('F1', p[0], p[1]).map((v) => v.toFixed(2)).join(',')).join(' ');
  const mini = `<div class="miniplan" style="aspect-ratio:1"><img src="${D.plans.F1.src || ''}" alt="一层平面与漫游路径"><svg class="path" viewBox="0 0 100 100" preserveAspectRatio="none"><polyline points="${walkPath}"/><circle class="cam" cx="-10" cy="-10" r="1.1"/></svg></div>
    <div class="cap" style="margin-top:0"><b>相机在平面上的位置</b><span>院门 → 玄关 → 餐厅 → 大厅</span></div>`;
  mount(orbitBlock, 'orbit360', compass, '360° 环绕', (t) => {
    const a = t * Math.PI * 2, dot = $('.dot', orbitBlock);
    dot.setAttribute('cx', 120 + 86 * Math.sin(a));
    dot.setAttribute('cy', 120 + 86 * Math.cos(a));
  });
  mount(walkBlock, 'walk_f1', mini, '一层漫游', (t) => {
    const [x, z] = walkAt(t), [left, top] = toPercent('F1', x, z), cam = $('.cam', walkBlock);
    cam.setAttribute('cx', left.toFixed(2));
    cam.setAttribute('cy', top.toFixed(2));
  });

  /* ---------- 07 复盘：耗时 ---------- */
  const NAMES = { audit: '审计', test: '测试', stills: '静帧 ×12', plan: '平面图 ×2', video: '视频 480 帧', html: '打包' };
  const bars = $('#bars'), entries = Object.entries(D.timing).filter(([k]) => k in NAMES), longest = Math.max(...entries.map(([, v]) => v), 1);
  entries.forEach(([key, seconds], i) => {
    const row = el('div', '', `<span style="width:${Math.max(3, (seconds / longest) * 100)}%;--i:${i}"></span>`);
    row.insertAdjacentHTML('afterbegin', NAMES[key]);
    row.insertAdjacentHTML('beforeend', `<em style="font-style:normal;color:var(--ink-3)">${seconds < 10 ? seconds.toFixed(1) : Math.round(seconds)} s</em>`);
    row.style.setProperty('--i', i);
    bars.appendChild(row);
  });
})();

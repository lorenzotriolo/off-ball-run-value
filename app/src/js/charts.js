/* Chart parts. Every chart is drawn at the real width of its box, so text keeps its size on a phone. */
const boxWidth = id => Math.max(280, $(id).clientWidth || 700);
const svg = (w, h, body, alt) => `<svg class="chart" viewBox="0 0 ${w} ${h}" role="img" aria-label="${esc(alt)}">${body}</svg>`;
const T = (x, y, t, c = '', a = 'start') => `<text x="${x}" y="${y}" class="${c}" text-anchor="${a}">${esc(t)}</text>`;
const line = (x1, y1, x2, y2, c, w = 1, more = '') => `<line x1="${x1}" y1="${y1}" x2="${x2}" y2="${y2}" stroke="${c}" stroke-width="${w}" ${more}/>`;
const dot = (x, y, r, c, more = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}" stroke="var(--bg)" stroke-width="1.5" ${more}/>`;
const ring = (x, y, more = '') => `<circle cx="${x}" cy="${y}" r="5" fill="var(--bg)" stroke="var(--muted)" stroke-width="2" ${more}/>`;
const bar = (x, y, w, h, c, more = '') => `<rect x="${x}" y="${y}" width="${Math.max(0, w)}" height="${h}" fill="${c}" ${more}/>`;
const tt = t => `data-t="${esc(t)}"`;
const legend = list => `<ul class="legend">${list.map(([c, t, hollow]) => `<li><svg width="14" height="14" aria-hidden="true"><circle cx="7" cy="7" r="${hollow ? 5 : 6}" fill="${hollow ? 'none' : c}" stroke="${hollow ? c : 'none'}" stroke-width="2"/></svg>${t}</li>`).join('')}</ul>`;

/* rows of a dot with its interval: [{ name, v, lo, hi, color, text, tip, ref }] */
function intervals(id, list, { min, max, ticks, label, alt, marks = [], left }) {
  const W = boxWidth(id), L = left ?? Math.min(250, W * .4), R = 24, H = 40, top = marks.length ? 44 : 24, x = v => L + (Math.max(min, Math.min(max, v)) - min) / (max - min) * (W - L - R), end = top + list.length * H;
  let b = '';
  ticks.forEach(t => { b += line(x(t), top - 4, x(t), end, 'var(--line)', 1) + T(x(t), end + 18, label(t), 'm', 'middle'); });
  marks.forEach(m => { b += line(x(m.at), top - 10, x(m.at), end, 'var(--ink)', 1.5, 'stroke-dasharray="3 4"') + T(x(m.at), top - 18, m.text, '', m.anchor || 'middle'); });
  list.forEach((r, i) => {
    const y = top + (i + .5) * H, words = wrapText(r.name, (L - 14) / 7.2);
    words.forEach((t, k) => { b += T(0, y + 5 + (k - (words.length - 1) / 2) * 16, t, r.bold ? 'b' : ''); });
    if (r.lo != null) b += line(x(r.lo), y, x(r.hi), y, r.color, 6, `stroke-linecap="round" opacity=".35" ${tt(r.tip)}`);
    b += dot(x(r.v), y, 7, r.color, tt(r.tip));
  });
  return svg(W, end + 26, b, alt);
}
function wrapText(t, n) {
  const out = [''];
  String(t).split(' ').forEach(w => { if ((out.at(-1) + ' ' + w).trim().length > n && out.at(-1)) out.push(w); else out[out.length - 1] = (out.at(-1) + ' ' + w).trim(); });
  return out;
}

/* round charts. item: { name, color, p[], lo[], hi[], tag(i), tip(i) }; labels: ['Pace|with ball', ...] */
const polar = (cx, cy, r, a) => [cx + r * Math.sin(a), cy - r * Math.cos(a)];
function wedge(cx, cy, r0, r1, a0, a1) {
  const [p, q, u, v] = [polar(cx, cy, r1, a0), polar(cx, cy, r1, a1), polar(cx, cy, r0, a1), polar(cx, cy, r0, a0)];
  return `M${p}A${r1} ${r1} 0 0 1 ${q}L${u}A${r0} ${r0} 0 0 0 ${v}Z`;
}
function around(cx, cy, r, labels, tag) {
  let b = '';
  labels.forEach((t, i) => {
    const a = (i + .5) / labels.length * 2 * Math.PI, [x, y] = polar(cx, cy, r, a), an = Math.abs(Math.sin(a)) < (cx < 200 ? .2 : .35) ? 'middle' : Math.sin(a) > 0 ? 'start' : 'end', [main, sub] = t.split('|');
    const k = main.length > 10 ? main.split(' ').reduce((o, w) => (o.length < 2 ? [...o, w] : [o[0], o[1] + ' ' + w]), []) : [main];
    if (sub) k.push(sub);
    if (tag) k.push(tag(i));
    const off = -Math.cos(a) * (k.length - 1) * 7.5;
    k.forEach((w, j) => { b += T(x, y + off + (j - (k.length - 1) / 2) * 15 + 4, w, tag && j === k.length - 1 ? 'b' : w === sub ? 'm' : '', an); });
  });
  return b;
}
function pizza(item, labels, width) {
  const W = Math.min(460, width), R = Math.min(132, W / 2 - 84), cx = W / 2, cy = R + 76, r0 = 24, z = v => r0 + (R - r0) * v / 100, N = labels.length;
  let b = '';
  [25, 50, 75, 100].forEach(v => { b += `<circle cx="${cx}" cy="${cy}" r="${z(v)}" fill="none" stroke="var(--line)" stroke-width="${v === 50 ? 1.6 : .8}"/>`; });
  item.p.forEach((v, i) => {
    const a0 = i / N * 2 * Math.PI + .02, a1 = (i + 1) / N * 2 * Math.PI - .02, am = (a0 + a1) / 2, p = polar(cx, cy, z(item.lo[i]), am), q = polar(cx, cy, z(item.hi[i]), am);
    b += `<path d="${wedge(cx, cy, r0, R, a0, a1)}" fill="var(--panel)" ${tt(item.tip(i))}/><path d="${wedge(cx, cy, r0, Math.max(z(v), r0 + 2), a0, a1)}" fill="${item.color}" ${tt(item.tip(i))}/>` + line(...p, ...q, 'var(--ink)', 2, 'pointer-events="none"');
  });
  return `<div style="max-width:${W}px;margin-inline:auto">${svg(W, 2 * cy, b + around(cx, cy, R + 14, labels, item.tag), `Pizza chart of ${item.name}`)}</div>`;
}
function radar(items, labels, width) {
  const W = Math.min(620, width), R = Math.min(170, W / 2 - 74), cx = W / 2, cy = R + 52, z = v => R * v / 100, N = labels.length;
  let b = '';
  [25, 50, 75, 100].forEach(v => { b += `<circle cx="${cx}" cy="${cy}" r="${z(v)}" fill="none" stroke="var(--line)" stroke-width="${v === 50 ? 1.6 : .8}"/>`; });
  labels.forEach((_, i) => { b += line(cx, cy, ...polar(cx, cy, R, (i + .5) / N * 2 * Math.PI), 'var(--line)', .8); });
  items.forEach(it => {
    const pt = it.p.map((v, i) => polar(cx, cy, z(v), (i + .5) / N * 2 * Math.PI));
    b += `<polygon points="${pt.join(' ')}" fill="${it.color}" fill-opacity=".16" stroke="${it.color}" stroke-width="2.5"/>` + pt.map((q, i) => dot(...q, 5, it.color, tt(it.tip(i)))).join('');
  });
  return `<div style="max-width:${W}px;margin-inline:auto">${svg(W, 2 * cy, b + around(cx, cy, R + 16, labels), 'Radar of ' + items.map(i => i.name).join(' and '))}</div>`;
}
function ranges(id, items, names, axis) {
  const W = boxWidth(id), small = W < 560, L = small ? 0 : 260, h = (items.length > 1 ? 48 : 38) + (small ? 18 : 0), x = v => L + 8 + v / 100 * (W - L - 24);
  let b = '', y = 26;
  axis.forEach(([v, t]) => { b += T(x(v), 12, t, 'm', v === 0 ? 'start' : v === 100 ? 'end' : 'middle'); });
  names.forEach((m, i) => {
    b += T(0, small ? y + 18 : y + h / 2 + 5, m) + line(0, y + h, W, y + h, 'var(--line)', .8);
    items.forEach((it, j) => {
      const q = y + h / 2 + (small ? 10 : 0) + (items.length > 1 ? (j ? 10 : -8) : 0);
      b += line(x(it.lo[i]), q, x(it.hi[i]), q, it.color, 6, `stroke-linecap="round" opacity=".35" ${tt(it.tip(i))}`) + dot(x(it.p[i]), q, 7, it.color, tt(it.tip(i)));
    });
    y += h;
  });
  return svg(W, y + 4, line(x(50), 22, x(50), y, 'var(--muted)', 1, 'stroke-dasharray="3 4"') + b, 'Position in the group with ranges');
}
/* the three views of a profile share one switch */
const VIEW_HELP = {
  pizza: 'Longer slice: higher in the group. The thin line is the 95% range.',
  radar: 'Good for shape, poor for detail: the area depends on the order of the metrics, and ranges are not shown.',
  ranges: 'Dot: place in the group. Pale bar: 95% range. When two bars overlap widely, the data cannot separate the two.',
};
function profile(id, view, items, labels, names, axis) {
  const w = boxWidth(id), pair = items.length > 1 && w >= 640;
  $(id).innerHTML = (view === 'pizza' ? `<div class="two">${items.map(i => `<div>${pizza(i, labels, pair ? (w - 32) / 2 : w)}</div>`).join('')}</div>` : view === 'radar' ? radar(items, labels, w) : ranges(id, items, names, axis)) + `<figcaption>${VIEW_HELP[view]}</figcaption>`;
}
function viewSwitch(id, start, change) {
  $(id).innerHTML = Object.keys(VIEW_HELP).map(v => `<button type="button" data-v="${v}" aria-pressed="${v === start}">${v[0].toUpperCase() + v.slice(1)}</button>`).join('');
  $(id).onclick = e => { const v = e.target.dataset.v; if (!v) return; $(id).querySelectorAll('button').forEach(b => b.setAttribute('aria-pressed', b.dataset.v === v)); change(v); };
}

/* a strip of dots that never overlap: pts = [{ v, tip, color, name }] */
function strip(id, pts, { unit, digits, alt, note }) {
  const W = boxWidth(id), v = pts.map(p => p.v), lo = Math.min(...v), hi = Math.max(...v), x = t => 16 + (t - lo) / (hi - lo || 1) * (W - 32), at = [];
  [...pts].sort((a, b) => a.v - b.v).forEach(p => { let y = 0, k = 0; const px = x(p.v); while (at.some(q => Math.hypot(q.x - px, q.y - y) < 13)) { k++; y = (k % 2 ? 1 : -1) * Math.ceil(k / 2) * 4; } at.push({ x: px, y, p }); });
  const up = Math.max(36, ...at.map(q => Math.abs(q.y))) + 36, H = up * 2 + 20;
  let b = '';
  at.sort((a, c) => !!a.p.color - !!c.p.color).forEach(q => { b += dot(q.x, up + q.y, q.p.color ? 8 : 6, q.p.color || 'var(--rest)', tt(q.p.tip)); });
  at.filter(q => q.p.color).forEach(q => { const low = q.p.color.includes('--b'), y = low ? H - 34 : 14; b += line(q.x, low ? y - 14 : y + 5, q.x, up + q.y + (low ? 9 : -9), q.p.color, 1.5) + T(q.x, y, q.p.name, 'b', q.x < 100 ? 'start' : q.x > W - 100 ? 'end' : 'middle'); });
  b += T(8, H, fmt(lo, digits), 'm') + T(W - 8, H, fmt(hi, digits), 'm', 'end') + T(W / 2, H, unit, 'm', 'middle');
  $(id).innerHTML = svg(W, H + 6, b, alt) + `<figcaption>${note}</figcaption>`;
}
/* two metrics: pts = [{ x, y, tip, color, name, show }], axes = { name, unit, digits } */
function scatter(id, pts, ax, ay, note) {
  const W = boxWidth(id), H = Math.min(520, Math.max(360, W * .62)), L = 50, B = 50, ext = k => { const v = pts.map(p => p[k]), a = Math.min(...v), c = Math.max(...v), d = (c - a) * .08 || 1; return [a - d, c + d]; };
  const [x0, x1] = ext('x'), [y0, y1] = ext('y'), x = v => L + (v - x0) / (x1 - x0) * (W - L - 8), y = v => H - B - (v - y0) / (y1 - y0) * (H - B - 30), avg = k => pts.reduce((s, p) => s + p[k], 0) / pts.length;
  let b = line(x(avg('x')), 30, x(avg('x')), H - B, 'var(--line)') + line(L, y(avg('y')), W - 8, y(avg('y')), 'var(--line)');
  [0, .5, 1].forEach(f => { b += T(L + f * (W - L - 8), H - B + 20, fmt(x0 + f * (x1 - x0), ax.digits), 'm', f ? (f === 1 ? 'end' : 'middle') : 'start') + T(L - 8, y(y0 + f * (y1 - y0)) + 5, fmt(y0 + f * (y1 - y0), ay.digits), 'm', 'end'); });
  b += T(W - 8, H - 6, `${ax.name}${W > 620 ? ` (${ax.unit})` : ''}`, 'b', 'end') + T(0, 14, `${ay.name}${W > 620 ? ` (${ay.unit})` : ''}`, 'b');
  const taken = [];
  [...pts].sort((a, c) => !!c.color - !!a.color).forEach(p => {
    const px = x(p.x), py = y(p.y);
    p.mark = dot(px, py, p.color ? 8 : 6, p.color || 'var(--rest)', tt(p.tip));
    if (!p.show && !p.color) return;
    const w = p.name.length * 7.4, spots = [[px + 11, py + 5, 'start'], [px - 11, py + 5, 'end'], [px, py - 12, 'middle'], [px, py + 22, 'middle'], [px + 9, py - 9, 'start'], [px + 9, py + 19, 'start'], [px - 9, py - 9, 'end'], [px - 9, py + 19, 'end']].map(([a, c, k]) => ({ a, c, k, l: k === 'start' ? a : k === 'end' ? a - w : a - w / 2, t: c - 12 }));
    const ok = s => s.l > 0 && s.l + w < W && !taken.some(o => s.l < o.l + o.w && s.l + w > o.l && Math.abs(s.t - o.t) < 15) && !pts.some(o => o !== p && x(o.x) > s.l - 7 && x(o.x) < s.l + w + 7 && Math.abs(y(o.y) - s.t - 7) < 13);
    const s = spots.find(ok) || (p.color ? spots.find(q => q.l > 0 && q.l + w < W) : null);
    if (s) { taken.push({ l: s.l, t: s.t, w }); b += T(s.a, s.c, p.name, p.color ? 'b' : 'm', s.k); }
  });
  b += [...pts].sort((a, c) => !!a.color - !!c.color).map(p => p.mark).join('');
  $(id).innerHTML = svg(W, H, b, `${ax.name} against ${ay.name}`) + `<figcaption>${note}</figcaption>`;
}

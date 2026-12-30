/* Method: figures, and the pitch control lab. */
{
  const N = NUMBERS, pts = (v, d = 3) => signed(v, d);
  function ghost() {
    const W = boxWidth('m-ghost'), names = { 'constant position': 'Stays where they are', 'constant velocity': 'Keeps the same speed', 'damped velocity': 'Slows down', 'ghost': 'Our forecast' }, L = 170, list = N.ghost.filter(g => g[0] === 2 && names[g[1]]), f = (W - L - 60) / 3.7;
    return svg(W, list.length * 38, list.map(([, k, e], i) => T(0, i * 38 + 22, names[k], k === 'ghost' ? 'b' : '') + bar(L, i * 38 + 4, e * f, 26, k === 'ghost' ? 'var(--g)' : 'var(--rest)') + T(L + e * f + 9, i * 38 + 22, e.toFixed(2) + ' m', 'b')).join(''), 'Average error of the forecast after two seconds') + '<figcaption>Average distance between forecast and real position after two seconds, on matches the model never saw.</figcaption>';
  }
  const NAMES = ['Random moment, idle player', 'During a run, player far away', 'Same player, four seconds earlier'];
  const placebo = () => intervals('m-placebo', N.placebo.map((p, i) => ({ name: NAMES[i], v: p[1], lo: p[2], hi: p[3], color: 'var(--rest)', tip: `${pts(p[1])} points (${minus(p[2].toFixed(3))} to ${minus(p[3].toFixed(3))})\n${p[4].toLocaleString('en')} windows` }))
    .concat({ name: 'Real unserved runs', bold: true, v: N.value.paired[0], lo: N.value.paired[1], hi: N.value.paired[2], color: 'var(--a)', tip: `${pts(N.value.paired[0])} points\n${N.value.paired[3]} runs, each minus the same player 4 s earlier` }),
  { min: -.08, max: .08, ticks: [-.08, -.04, 0, .04, .08], label: t => signed(t, 2), alt: 'Placebo tests and real runs' }) + '<figcaption>Points of dangerous space for team-mates, with 95% intervals. Grey rows should sit on zero.</figcaption>';
  function control() {
    const pick = [['One marker follows by 2\u00a0m', 'follow', 2], ['All near defenders follow by 1\u00a0m', 'follow, all', 1], ['Marker pulled 2\u00a0m from goal', 'pulled out', 2]], need = N.control[0][5];
    return intervals('m-control', pick.map(([name, k, m]) => { const c = N.control.find(r => r[0] === k && r[1] === m); return { name, v: c[2], lo: c[3], hi: c[4], color: 'var(--b)', tip: `${pts(c[2])} points\n95% interval ${minus(c[3].toFixed(3))} to ${minus(c[4].toFixed(3))}` }; }), { min: -.13, max: .13, ticks: [-.1, 0, .1], label: t => signed(t, 1), marks: [{ at: need, text: 'needed to be seen', anchor: 'end' }], alt: 'Response of the measure to known displacements' }) + `<figcaption>The dashed line is the smallest effect we would find 80% of the time, ${need.toFixed(3)} points.</figcaption>`;
  }
  const G = (w, t, m) => N.gate5c.find(r => r[0] === w && r[1] === t && r[2] === m);
  $('m-gate').innerHTML = rows(['Check', 'More dangerous than the ball', 'Penalty area only'], [
    ['Marker pulled 2 m out: value', ...['G1', 'G2'].map(w => pts(G(w, 'pulled out', 2)[3]))], ['Value needed to be seen', ...['G1', 'G2'].map(w => G(w, 'pulled out', 2)[6].toFixed(3))],
    ['False alarms that sit on zero', ...['G1', 'G2'].map(w => { const p = N.gate5c.filter(r => r[0] === w && /^P\d/.test(r[1])); return `${p.filter(r => r[4] <= 0 && r[5] >= 0).length} of ${p.length}`; })], Object.assign(['Used on real runs', 'No', 'No'], { hi: true })]);
  $('m-added').textContent = pc(N.unserved[5]);
  $('m-shift').textContent = `Two seconds into an unserved run, nearby defenders are ${N.shift.towards_goal[0].toFixed(2)} m closer to their own goal than forecast (95% interval ${N.shift.towards_goal[1].toFixed(2)} to ${N.shift.towards_goal[2].toFixed(2)}), in ${N.shift.towards_goal[3]} matches out of 20. They move, and our measure of space does not turn it into value.`;
  $('m-log').textContent = `The best simple alternative, pass distance, scores ${N.logloss['all|distance'].toFixed(3)} and pitch control ${N.logloss['all|control'].toFixed(3)} (lower is better). SkillCorner's own pass model still does better on the passes it covers: ${N.logloss['xPass available|xPass (SkillCorner)'].toFixed(3)} against ${N.logloss['xPass available|control'].toFixed(3)}.`;

  /* lab: drag a player and watch the space change */
  const clip = CLIPS.find(c => c.type === 'run_ahead_of_the_ball' && c.pick === 'largest'), f = clip.start + 20, lab = new Pitch($('lab'), [-54.5, 54.5], LOOK), ball = clip.ball[f];
  let P, first, held = -1, sel = -1;
  const map = () => controlMap(P.filter(p => p.att).map(p => p.at), P.filter(p => !p.att).map(p => p.at), ball, GRID, LAB);
  const reset = () => { P = clip.pos[f].map((p, i) => p && { at: [...p], att: clip.attack[i], seen: !!clip.seen[f][i], runner: i === clip.runner }).filter(Boolean); const m = map(); first = [spaceValue(m, LAB.w), gainValue(m, LAB.w, ball, GRID)]; const r = P.find(p => p.runner).at, d = p => p.att || p.at[0] > 45 ? Infinity : Math.hypot(p.at[0] - r[0], p.at[1] - r[1]); sel = P.reduce((b, p, i) => d(p) < d(P[b]) ? i : b, 0); };
  function draw() {
    if (!lab.c) return;
    const m = map(), c = lab.c, now = [spaceValue(m, LAB.w), gainValue(m, LAB.w, ball, GRID)];
    lab.clear(); lab.cellsOf(m, v => v > .5 ? c.attack : c.defence, v => Math.abs(v - .5) * .9); lab.lines();
    P.forEach((p, i) => lab.player(p.at, p.att ? c.attack : c.defence, true, i === sel)); lab.ball(ball);
    ['lab-all', 'lab-gain'].forEach((id, i) => { const d = now[i] - first[i]; $(id).textContent = `${now[i].toFixed(1)} points${Math.abs(d) < .005 ? '' : `, ${signed(d, 2)} from the start`}`; });
  }
  const where = e => { const b = lab.cv.getBoundingClientRect(); return lab.at(e.clientX - b.left, e.clientY - b.top); }, keep = ([x, y]) => [Math.max(-52, Math.min(52, x)), Math.max(-33.5, Math.min(33.5, y))];
  lab.cv.onpointerdown = e => { const q = where(e), d = P.map(p => Math.hypot(p.at[0] - q[0], p.at[1] - q[1])), i = d.indexOf(Math.min(...d)); if (d[i] * lab.S < 28) { held = sel = i; lab.cv.setPointerCapture(e.pointerId); draw(); } };
  lab.cv.onpointermove = e => { if (held >= 0) { P[held].at = keep(where(e)); draw(); } };
  lab.cv.onpointerup = lab.cv.onpointercancel = () => { held = -1; };
  lab.cv.onkeydown = e => {
    const step = { ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, 1], ArrowDown: [0, -1] }[e.key];
    if (step) P[sel].at = keep([P[sel].at[0] + step[0], P[sel].at[1] + step[1]]); else if (e.key === 'n' || e.key === 'N') sel = (sel + 1) % P.length; else return;
    e.preventDefault(); draw();
  };
  $('lab-reset').onclick = () => { reset(); draw(); };
  $('lab-out').onclick = () => { reset(); const p = P[sel], d = [52.5 - p.at[0], -p.at[1]], n = Math.hypot(...d); p.at = keep([p.at[0] - 5 * d[0] / n, p.at[1] - 5 * d[1] / n]); draw(); };
  reset();

  const links = [...document.querySelectorAll('.toc a')];
  const watch = new IntersectionObserver(list => list.filter(e => e.isIntersecting).forEach(e => links.forEach(a => a.toggleAttribute('aria-current', a.hash === '#method/' + e.target.id.slice(2)))), { rootMargin: '-10% 0px -75% 0px' });
  document.querySelectorAll('.doc section').forEach(s => watch.observe(s));
  PAGES.method = {
    draw() { $('m-ghost').innerHTML = ghost(); $('m-placebo').innerHTML = placebo(); $('m-control').innerHTML = control(); if (lab.size()) draw(); },
    show(arg) { if (arg) $('m-' + arg)?.scrollIntoView(); },
  };
}

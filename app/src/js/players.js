/* Players. */
const PLAYER_LABELS = ['Total distance', 'High-speed running', 'Sprint distance', 'High accel.', 'High decel.', 'Peak speed', 'Pace|with ball', 'Fast running|with ball', 'Pace|without ball', 'Fast running|without ball'];
const pnum = (v, i) => fmt(v, METRICS[i][2]);
function playerItem(p, color) {
  return { name: p.name, color, p: p.p, lo: p.lo, hi: p.hi, tag: i => p.p[i], tip: i => `${p.name}\n${METRICS[i][0]}: ${pnum(p.v[i], i)} ${METRICS[i][1]}\nPercentile ${p.p[i]}, range ${p.lo[i]} to ${p.hi[i]}` };
}
{
  let view = 'pizza';
  const pool = () => PLAYERS.filter(p => p.role === $('role').value);
  const chosen = () => { const P = pool(), a = P[$('pa').value], b = P[$('pb').value]; return [[a, 'var(--a)'], ...(b && b !== a ? [[b, 'var(--b)']] : [])]; };
  function fill() {
    const P = pool(), list = P.map((p, i) => [i, `${p.name} (${shortTeam(p.team)})`]), best = [...P.keys()].sort((a, b) => P[b].n - P[a].n);
    options('pa', list); options('pb', [[-1, 'Nobody'], ...list]); $('pa').value = best[0]; $('pb').value = best[1];
  }
  function draw() {
    const C = chosen(), P = pool(), items = C.map(([p, c]) => playerItem(p, c)), color = p => C.find(([q]) => q === p)?.[1];
    $('pwho').innerHTML = C.map(([p], i) => `<span class="key ${i ? 'b' : 'a'}">${esc(p.name)}</span>, ${esc(shortTeam(p.team))}, ${p.n} matches`).join(' and ');
    profile('f-profile', view, items, PLAYER_LABELS, METRICS.map(m => m[0]), [[0, 'lowest'], [50, 'middle'], [100, 'highest']]);
    $('t-profile').innerHTML = rows(['Metric', ...C.map(([p]) => esc(p.name)), `Median of ${P.length}`], METRICS.map((m, i) => [`${m[0]} <span class="small">${m[1]}</span>`, ...C.map(([p]) => pnum(p.v[i], i)), pnum(median(P.map(p => p.v[i])), i)]));
    const s = +$('ms').value, x = +$('mx').value, y = +$('my').value;
    strip('f-swarm', P.map(p => ({ v: p.v[s], name: p.name, color: color(p), tip: playerItem(p).tip(s) })), { unit: METRICS[s][1], digits: METRICS[s][2], alt: `${METRICS[s][0]} of every player in the position`, note: `${P.length} ${ROLE[$('role').value].toLowerCase()}. Point at a dot to see the name.` });
    const axis = i => ({ name: METRICS[i][0], unit: METRICS[i][1], digits: METRICS[i][2] });
    scatter('f-scatter', P.map(p => ({ x: p.v[x], y: p.v[y], name: p.name, color: color(p), tip: `${p.name}, ${shortTeam(p.team)}\n${pnum(p.v[x], x)} ${METRICS[x][1]}\n${pnum(p.v[y], y)} ${METRICS[y][1]}` })), axis(x), axis(y), 'The two lines mark the average of the position.');
  }
  options('role', Object.entries(ROLE).slice(1)); $('role').value = 'Center Forward';
  ['ms', 'mx', 'my'].forEach((id, k) => { options(id, METRICS.map((m, i) => [i, m[0]])); $(id).value = [2, 7, 9][k]; $(id).onchange = draw; });
  $('role').onchange = () => { fill(); draw(); }; $('pa').onchange = $('pb').onchange = draw;
  viewSwitch('pview', view, v => { view = v; draw(); }); fill();
  PAGES.players = {
    draw,
    show(arg) { const p = PLAYERS[arg]; if (!p) return; $('role').value = p.role; fill(); $('pa').value = pool().indexOf(p); if ($('pb').value === $('pa').value) $('pb').value = -1; },
  };
}

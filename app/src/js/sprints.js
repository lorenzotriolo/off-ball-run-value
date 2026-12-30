/* Sprints: whose ball, when, where, what for, and does the opponent run too. */
{
  const S = SPRINTS, ci = v => `95% interval ${pc(v[1])} to ${pc(v[2])}`;
  const tr = S.phase.transition, tt_ = S.time.transition, B = S.runs.behind, M = S.mirror.all;
  $('s-n').textContent = S.n.toLocaleString('en');
  $('h-role').textContent = `${pc(S.possession.opponents[0])} of sprint metres come while the opponents have the ball`;
  $('p-role').textContent = `It depends on the job. For centre forwards ${pc(S.role['Center Forward'][0])} of sprint metres come with their own team on the ball, for centre backs ${pc(S.role['Central Defender'][0])}. One sprint total mixes two different jobs.`;
  $('h-when').textContent = `Transitions fill ${pc(tt_[0])} of possession time and ${pc(tr[0])} of sprint metres`;
  $('p-when').textContent = `Per minute, a team in transition sprints about ${Math.round(tr[0] / tt_[0])} times as much as over its possession as a whole. Matches differ a lot, so the estimate is wide (${ci(tr)}).`;
  $('h-what').textContent = `${pc(S.served['not targeted'][0])} of the sprint metres in logged runs get no pass`;
  $('p-what').textContent = `With their own team on the ball, players spend ${pc(S.purpose['logged run'][0])} of their sprint metres in runs that SkillCorner logs as a passing option and ${pc(S.purpose['with the ball'][0])} carrying the ball. The rest are sprints that were not a likely option for a pass.`;
  $('h-behind').textContent = `Runs in behind: a pass is aimed at ${pc(B.targeted[0])}, and ${pc(B.received[0])} reach the runner`;
  $('p-behind').textContent = `They are among the most expensive runs, ${B.hi.toFixed(1)} m above 20 km/h each, or ${B.full.toFixed(1)} m if we count until the runner slows down. When a pass was aimed at one, about ${pc(B.received[0] / B.targeted[0])} arrived.`;
  $('h-mirror').textContent = `In ${pc(M[0])} of sprints the nearest opponent goes fast too`;
  $('p-mirror').textContent = `At the same moment, the opponent nearest to a random team-mate goes above 20 km/h in ${pc(M[1])} of cases. Next to a team-mate who is not running it is ${pc(M[5])}. We cannot tell who follows whom: both may chase the same ball.`;

  function role() {
    const W = boxWidth('f-role'), L = 128, w = W - L, R = Object.entries(S.role).sort((a, b) => b[1][0] - a[1][0]);
    return legend([['var(--a)', 'Own team on the ball'], ['var(--b)', 'Opponents']]) + svg(W, R.length * 46 + 12, R.map(([k, v], i) => { const y = 12 + i * 46, x = w * v[0]; return T(0, y + 22, ROLE[k]) + bar(L, y, x - 1, 34, 'var(--a)', tt(`${ROLE[k]}, own team on the ball: ${pc(v[0])}\n${ci(v)}`)) + bar(L + x + 1, y, w - x - 1, 34, 'var(--b)', tt(`${ROLE[k]}, opponents on the ball: ${pc(1 - v[0])}`)) + T(L + 10, y + 22, pc(v[0]), 'on') + T(W - 10, y + 22, pc(1 - v[0]), 'on', 'end'); }).join(''), 'Share of sprint metres with own team or opponents on the ball, by position');
  }
  function when() {
    const W = boxWidth('f-when'), L = 110, x = v => L + v / .4 * (W - L - 12), P = Object.keys(PHASE).sort((a, b) => S.phase[b][0] / S.time[b][0] - S.phase[a][0] / S.time[a][0]);
    return legend([['var(--muted)', 'Share of time', 1], ['var(--a)', 'Share of sprint metres']]) + svg(W, P.length * 40 + 30, P.map((k, i) => { const y = 24 + i * 40, a = S.time[k], c = S.phase[k]; return T(0, y + 5, PHASE[k], k === 'transition' ? 'b' : '') + line(L, y, W, y, 'var(--line)', .8) + line(x(c[1]), y, x(c[2]), y, 'var(--a)', 8, `opacity=".3" ${tt(ci(c))}`) + line(x(a[0]), y, x(c[0]), y, 'var(--muted)', 2) + ring(x(a[0]), y, tt(`${PHASE[k]}: ${pc(a[0])} of possession time`)) + dot(x(c[0]), y, 7.5, 'var(--a)', tt(`${PHASE[k]}: ${pc(c[0])} of sprint metres\n${ci(c)}`)); }).join('') + [0, .1, .2, .3, .4].map(v => T(x(v), P.length * 40 + 26, pc(v), 'm', v === .4 ? 'end' : 'middle')).join(''), 'Share of possession time and of sprint metres by phase of play') + '<figcaption>Own team on the ball. Pale band: 95% interval. Phases are labelled by SkillCorner.</figcaption>';
  }
  function what() {
    const TY = Object.entries(S.types).map(([k, v]) => [k, v, v[0] + v[1]]).filter(t => t[2] > .01).sort((a, b) => b[2] - a[2]), W = boxWidth('f-what'), L = 142, f = (W - L - 48) / TY[0][2];
    return legend([['var(--a)', 'A pass was aimed at the runner'], ['var(--rest)', 'No pass']]) + svg(W, TY.length * 38 + 10, TY.map(([k, v, t], i) => { const y = 10 + i * 38; return T(0, y + 18, TYPE[k]) + bar(L, y, v[0] * f - 1, 26, 'var(--a)', tt(`${TYPE[k]}, pass aimed: ${pc(v[0])} of all sprint metres in runs`)) + bar(L + v[0] * f + 1, y, v[1] * f - 1, 26, 'var(--rest)', tt(`${TYPE[k]}, no pass: ${pc(v[1])} of all sprint metres in runs`)) + T(L + t * f + 9, y + 18, pc(t), 'b'); }).join(''), 'Sprint metres in logged runs by type and by whether a pass was aimed at the runner');
  }
  function mirror() {
    const W = boxWidth('f-mirror'), x = v => 10 + v * (W - 20), list = [['Own team on the ball', S.mirror['own team in possession']], ['Opponents on the ball', S.mirror['opponents in possession']]];
    return legend([['var(--a)', 'Opponent nearest to the sprinter'], ['var(--muted)', 'Opponent nearest to a random team-mate', 1]]) + svg(W, 170, list.map(([k, v], i) => { const y = 60 + i * 84; return T(0, y - 38, k, 'b') + line(x(0), y, x(1), y, 'var(--line)') + line(x(v[1]), y, x(v[0]), y, 'var(--muted)', 2) + ring(x(v[1]), y) + dot(x(v[0]), y, 7.5, 'var(--a)', tt(`Difference: ${Math.round(100 * v[2])} points\n95% interval ${Math.round(100 * v[3])} to ${Math.round(100 * v[4])}`)) + T(x(v[0]), y - 14, pc(v[0]), 'b', 'middle') + T(x(v[1]), y - 14, pc(v[1]), '', 'middle'); }).join(''), 'Share of sprints in which the nearest opponent exceeds 20 km/h');
  }
  function maps() {
    [['map1', 'own team', '--a'], ['map2', 'opponents', '--b']].forEach(([id, side, c]) => {
      const d = S.map[`${side}|${$('maprole').value}`], top = Math.max(...d), l = a => `<path d="${a}" fill="none" stroke="var(--muted)" stroke-width="1" pointer-events="none"/>`;
      $(id).innerHTML = svg(420, 272, d.map((v, i) => bar(Math.floor(i / 10) * 21, (9 - i % 10) * 27.2, 21.2, 27.4, `var(${c})`, `fill-opacity="${(v / top * .95).toFixed(3)}" ${tt((v / 10).toFixed(1) + '% of these sprint metres')}`)).join('') + l('M0 0H420V272H0ZM210 0V272M0 55.4H66V216.6H0M420 55.4H354V216.6H420M173.4 136a36.6 36.6 0 1 0 73.2 0a36.6 36.6 0 1 0 -73.2 0'), `Map of sprint metres, ${side} on the ball`);
    });
  }
  options('maprole', Object.entries(ROLE)); $('maprole').onchange = maps;
  $('t-behind').innerHTML = rows(['Run type', 'Per team and match', 'Metres above 20 km/h', 'Until they slow down', 'Pass aimed', 'Received'], Object.entries(S.runs).sort((a, b) => b[1].hi - a[1].hi).map(([k, v]) => Object.assign([TYPE[k], v.per.toFixed(1), v.hi.toFixed(1), v.full.toFixed(1), pc(v.targeted[0]), pc(v.received[0])], { hi: k === 'behind' })));
  PAGES.sprints = { draw() { $('f-role').innerHTML = role(); $('f-when').innerHTML = when(); $('f-what').innerHTML = what(); $('f-mirror').innerHTML = mirror(); maps(); } };
}

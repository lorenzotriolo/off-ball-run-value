/* Teams. */
{
  let view = 'pizza', by = tm('sprint');
  const N = TEAMS.length, ROUND = TM.map((m, i) => i).filter(i => TM[i].label), RUN = TM.map((m, i) => i).filter(i => TYPE[TM[i].key]);
  const place = r => 100 * (N - r + .5) / N, val = (t, i) => fmt(t.v[i], TM[i].digits);
  const about = (t, i) => `${t.name}\n${TM[i].name}: ${val(t, i)} ${TM[i].unit}\n95% interval ${fmt(t.lo[i], TM[i].digits)} to ${fmt(t.hi[i], TM[i].digits)}\n${ordinal(t.rank[i])} of ${N}` + (t.best[i] === t.worst[i] ? '' : `, could be ${ordinal(t.best[i])} to ${ordinal(t.worst[i])}`);
  const item = (t, color) => ({ name: t.name, color, p: ROUND.map(i => place(t.rank[i])), lo: ROUND.map(i => place(t.worst[i])), hi: ROUND.map(i => place(t.best[i])), tag: k => ordinal(t.rank[ROUND[k]]), tip: k => about(t, ROUND[k]) });
  const chosen = () => { const a = TEAMS[$('ta').value], b = TEAMS[$('tb').value]; return [[a, 'var(--a)'], ...(b && b !== a ? [[b, 'var(--b)']] : [])]; };
  const color = t => chosen().find(([q]) => q === t)?.[1];

  function runs() {
    const W = boxWidth('f-runs'), L = Math.min(150, W * .36), H = 40, x = (i, v) => { const all = TEAMS.map(t => t.v[i]), lo = Math.min(...all), hi = Math.max(...all); return L + 12 + (v - lo) / (hi - lo) * (W - L - 24); };
    const order = [...RUN].sort((a, b) => median(TEAMS.map(t => t.v[b])) - median(TEAMS.map(t => t.v[a])));
    return svg(W, order.length * H * 1.25 + 4, order.map((i, k) => {
      const y = k * H * 1.25 + 14, all = TEAMS.map(t => t.v[i]);
      return T(0, y + 5, TM[i].name) + line(L + 12, y, W - 12, y, 'var(--line)') + [...TEAMS].sort((a, b) => !!color(a) - !!color(b)).map(t => dot(x(i, t.v[i]), y, color(t) ? 8 : 5.5, color(t) || 'var(--rest)', tt(about(t, i)))).join('') + T(L + 6, y + 24, fmt(Math.min(...all), 1), 'm') + T(W - 6, y + 24, fmt(Math.max(...all), 1), 'm', 'end');
    }).join(''), 'Runs of each type per 30 minutes with the ball, all teams');
  }
  function league() {
    const m = TM[by], list = [...TEAMS].sort((a, b) => b.v[by] - a.v[by]), lo = Math.min(...list.map(t => t.lo[by])), hi = Math.max(...list.map(t => t.hi[by])), W = boxWidth('f-league'), small = W < 560, L = small ? 128 : 190, R = 56, H = 38, x = v => L + (v - lo) / (hi - lo) * (W - L - R - 10), avg = list.reduce((s, t) => s + t.v[by], 0) / N;
    let b = line(x(avg), 20, x(avg), 26 + N * H, 'var(--muted)', 1, 'stroke-dasharray="3 4"') + T(x(avg), 13, 'league average', 'm', 'middle');
    list.forEach((t, k) => { const y = 26 + (k + .5) * H, c = color(t) || 'var(--rest)'; b += T(0, y + 5, `${t.rank[by]}`, 'm') + T(26, y + 5, t.name, color(t) ? 'b' : '') + line(x(t.lo[by]), y, x(t.hi[by]), y, c, 6, `stroke-linecap="round" opacity=".4" ${tt(about(t, by))}`) + dot(x(t.v[by]), y, 7, c, tt(about(t, by))) + T(W, y + 5, val(t, by), 'b', 'end'); });
    $('f-league').innerHTML = svg(W, 30 + N * H, b, `${m.name} of the 13 teams`) + `<figcaption>${m.name}, ${m.unit}. Pale bar: 95% interval.${LEAGUE.role_sensitive.includes(m.key) ? ' This order changes when we account for the positions each team uses, so read it with extra care.' : ''}</figcaption>`;
  }
  function draw() {
    const C = chosen();
    $('twho').innerHTML = C.map(([t], i) => `<span class="key ${i ? 'b' : 'a'}">${esc(t.name)}</span>, ${ordinal(t.pos)} with ${t.points} points`).join(' and ');
    profile('t-prof', view, C.map(([t, c]) => item(t, c)), ROUND.map(i => TM[i].label), ROUND.map(i => TM[i].name), [[0, '13th'], [50, '7th'], [100, '1st']]);
    $('t-table').innerHTML = rows(['Metric', ...C.map(([t]) => esc(t.name)), 'League median'], TM.map((m, i) => i).filter(i => !TYPE[TM[i].key]).map(i => [`${TM[i].name} <span class="small">${TM[i].unit}</span>`, ...C.map(([t]) => val(t, i)), fmt(median(TEAMS.map(t => t.v[i])), TM[i].digits)]));
    $('f-runs').innerHTML = runs(); league();
    const ax = v => v === 'points' ? { name: 'League points', unit: '26 matches', digits: 0 } : TM[v], get = (t, v) => v === 'points' ? t.points : t.v[v], x = $('tx').value, y = $('ty').value;
    scatter('t-scatter', TEAMS.map(t => ({ x: get(t, x), y: get(t, y), name: t.name, color: color(t), show: true, tip: `${t.name}\n${ax(x).name}: ${fmt(get(t, x), ax(x).digits)}\n${ax(y).name}: ${fmt(get(t, y), ax(y).digits)}` })), ax(x), ax(y), 'The two lines mark the league average. Point at a dot to see its team and values. Thirteen dots can line up by chance.');
    const squad = PLAYERS.map((p, i) => [p, i]).filter(([p]) => p.team === C[0][0].full).sort((a, b) => Object.keys(ROLE).indexOf(a[0].role) - Object.keys(ROLE).indexOf(b[0].role) || b[0].n - a[0].n);
    $('h-squad').textContent = `Who runs for ${C[0][0].name}`;
    $('squad').innerHTML = squad.map(([p, i]) => `<li><a href="#players/${i}">${esc(p.name)}</a><span class="small">${ROLE[p.role].replace(/s$/, '')}, ${p.n} matches</span></li>`).join('');
  }
  options('ta', TEAMS.map((t, i) => [i, t.name])); options('tb', [[-1, 'Nobody'], ...TEAMS.map((t, i) => [i, t.name])]); $('tb').value = 1;
  options('tm', TM.map((m, i) => [i, m.name])); $('tm').value = by;
  const axes = [['points', 'League points'], ...TM.map((m, i) => [i, m.name])]; options('tx', axes); options('ty', axes); $('tx').value = tm('hi_otip'); $('ty').value = tm('hi_tip');
  ['ta', 'tb', 'tx', 'ty'].forEach(id => { $(id).onchange = draw; }); $('tm').onchange = () => { by = +$('tm').value; league(); };
  viewSwitch('tview', view, v => { view = v; draw(); });
  PAGES.teams = { draw };
}

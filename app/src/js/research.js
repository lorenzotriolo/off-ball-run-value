/* Research: the Premier League studies next to our data. */
{
  const P = Object.fromEntries(LEAGUE.points.map(p => [p.metric, p])), say = p => `r\u00a0=\u00a0${p.r.toFixed(2)}, 95% interval ${minus(p.lo.toFixed(2))} to ${p.hi.toFixed(2)}`;
  const home = SPRINTS.matches[0], gap = SPRINTS.matches[1], M = SPRINTS.mirror.all, B = SPRINTS.runs.behind;
  $('r-home').textContent = `In our ${home[1]} matches the sprint metres of the two teams move together even more (r\u00a0=\u00a0${home[2].toFixed(2)}, ${home[3].toFixed(2)} to ${home[4].toFixed(2)}). Sprint by sprint, the nearest opponent also goes above 20 km/h ${pc(M[0])} of the time, against ${pc(M[1])} next to a random team-mate. Winners sprinted ${Math.round(gap[2])}\u00a0m more than losers per 90 observed minutes (${Math.round(gap[3])} to ${Math.round(gap[4])}, ${gap[1]} matches), too few matches to build on.`;
  $('r-split').textContent = `${pc(SPRINTS.possession.opponents[0])} of sprint metres come without the ball, and ${pc(SPRINTS.phase.transition[0])} of those with it come in transitions. So a single sprint total adds up two kinds of running that, in the Premier League, relate to points in opposite ways.`;
  $('r-behind').textContent = `The price and the return of each run: ${B.hi.toFixed(1)} m above 20 km/h (${B.full.toFixed(1)} until the runner slows down), a pass aimed at ${pc(B.targeted[0])}, received by ${pc(B.received[0])}. Linking runs to points takes far more than 20 matches.`;
  const row = (name, v, lo, hi, color, tip, bold) => ({ name, v, lo, hi, color, tip, bold });
  function compare() {
    const them = 'var(--b)', us = 'var(--a)', a = (m, n) => row(n, P[m].r, P[m].lo, P[m].hi, us, `A-League, 13 teams\n${say(P[m])}`, true);
    return legend([[them, 'Premier League, published'], [us, 'A-League 2024/25, 13 teams, with 95% interval']]) + intervals('r-compare', [
      row('Squad value', .807, null, null, them, 'Allen et al. 2026b: r = 0.81'), row('Possession', .74, null, null, them, 'Allen et al. 2026: r = 0.74'), a('possession', 'Possession, A-League'),
      row('Runs in behind', .364, null, null, them, 'Allen et al. 2026b: r = 0.36'), a('behind', 'Runs in behind, A-League'), row('Sprint distance', .25, null, null, them, 'Allen et al. 2026: r = 0.25'), a('sprint', 'Sprint distance, A-League'),
    ], { min: -.5, max: 1, ticks: [-.5, 0, .5, 1], label: t => minus(t), alt: 'Correlation with points in the Premier League studies and in the A-League', marks: [{ at: 0, text: 'no link' }] });
  }
  const TEXT = {
    sprint: () => `Teams that sprinted more finished higher (${say(P.sprint)}). The link looks stronger than in the Premier League, but the interval also holds their value. It is one of three links we checked, in one season.`,
    behind: () => `No clear link (${say(P.behind)}). The interval holds both zero and the Premier League value, so these 13 teams cannot settle it.`,
    possession: () => `More possession tends to go with more points (${say(P.possession)}), in line with the Premier League. The interval just reaches zero.`,
  };
  function league() {
    const k = $('rm').value, m = TM[tm(k)];
    $('r-text').textContent = TEXT[k]();
    scatter('r-scatter', TEAMS.map(t => ({ x: t.v[tm(k)], y: t.points, name: t.name, show: true, tip: `${t.name}\n${m.name}: ${fmt(t.v[tm(k)], m.digits)} ${m.unit}\n${t.points} points` })), m, { name: 'League points', unit: '26 matches', digits: 0 }, 'Season averages by SkillCorner, final table of the regular season. The lines mark the averages. Point at a dot to see its team.');
  }
  options('rm', ['sprint', 'behind', 'possession'].map(k => [k, k === 'behind' ? 'Runs in behind' : TM[tm(k)].name])); $('rm').onchange = league;
  PAGES.research = { draw() { $('r-compare').innerHTML = compare(); league(); } };
}

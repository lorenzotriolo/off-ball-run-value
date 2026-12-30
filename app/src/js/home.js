/* Landing. */
{
  const clip = CLIPS.find(c => c.type === 'cross_receiver' && c.pick === 'typical');
  const hero = new Replay($('hero-pitch'), [-37, 54.5], { ground: '#ff6b57', lines: '#ffb3a6', attack: '#12173a', defence: '#ffffff', ghost: '#ffffff', ink: '#12173a', soft: '#12173a', ball: '#12173a', run: '#12173a' }, { trail: 5, runColor: true, pause: 1800 });
  playButton('hero-play', hero);
  $('hero-cap').textContent = `A real run to attack a cross, ${clip.match}: ${Math.round(clip.metres)} m, ${Math.round(clip.hi)} of them above 20 km/h. The pass went elsewhere.`;
  const N = NUMBERS, S = SPRINTS;
  $('hero-n').textContent = pc(N.unserved[3]);
  $('f1-h').innerHTML = `${pc(N.unserved[0])} of the fast metres in <span style="white-space:nowrap">off-ball</span> runs are run without a pass`;
  $('f1-p').textContent = `An overlap costs ${Math.round(N.cost.overlap[0])} m above 20 km/h and a run in behind ${Math.round(N.cost.behind[0])} m. Coming short costs ${N.cost.coming_short[0].toFixed(1)} m. The type of run decides the bill. These metres stop where the provider ends the run: until the runner slows down, an overlap costs ${Math.round(N.cost.overlap[5])} m and a run in behind ${Math.round(N.cost.behind[5])} m.`;
  $('f2-h').textContent = `Transitions take ${pc(S.time.transition[0])} of the time and ${pc(S.phase.transition[0])} of the sprint metres`;
  $('f2-p').textContent = `Half of all sprint metres come while the opponents have the ball. A season total hides when and why a player sprinted.`;
  const v = N.value.paired;
  $('f3-p').textContent = `Two seconds after an unserved run starts, the dangerous space of team-mates changes by ${signed(v[0], 3)} points on average (95% interval ${minus(v[1].toFixed(3))} to ${v[2].toFixed(3)}). Nearby defenders do move: they drop ${N.shift.towards_goal[0].toFixed(2)} m more than expected. When we moved a marker out of position by hand, our measure called it a loss. So this says nothing about classic decoys.`;

  function unserved() {
    const W = boxWidth('f1-g'), list = Object.entries(N.cost).sort((a, b) => b[1][0] - a[1][0]), L = 142, H = 30, x = q => L + q / 17.5 * (W - L - 40);
    return svg(W, list.length * H, list.map(([k, c], i) => T(0, i * H + 19, TYPE[k]) + bar(L, i * H + 5, x(c[0]) - L, 20, k === 'overlap' || k === 'behind' ? 'var(--a)' : 'var(--rest)', tt(`${TYPE[k]}: ${c[0].toFixed(1)} m above 20 km/h per run\n95% interval ${c[1].toFixed(1)} to ${c[2].toFixed(1)}`)) + T(x(c[0]) + 8, i * H + 20, c[0].toFixed(c[0] < 10 ? 1 : 0), 'b')).join(''), 'Metres above 20 km/h per run, by type') + '<figcaption>Metres above 20 km/h per run, served or not.</figcaption>';
  }
  function transition() {
    const W = boxWidth('f2-g'), a = S.time.transition[0], b = S.phase.transition[0], row = (y, t, v) => T(0, y - 10, t) + bar(0, y, W, 34, 'var(--panel)') + bar(0, y, W * v, 34, 'var(--a)') + T(W * v + 10, y + 23, pc(v), 'b');
    return svg(W, 150, row(24, 'Share of possession time', a) + row(108, 'Share of sprint metres with own team on the ball', b), 'Transitions: share of time and of sprint metres');
  }
  const value = () => intervals('f3-g', [
    { name: 'Unserved runs', v: v[0], lo: v[1], hi: v[2], color: 'var(--a)', bold: true, tip: `${signed(v[0], 3)} points\n${v[3]} runs, each against the same player 4 s earlier` },
    ...[['Marker follows the runner by 2 m', 'follow', 2], ['Marker pulled 2 m out of position', 'pulled out', 2]].map(([name, k, m]) => { const c = N.control.find(r => r[0] === k && r[1] === m); return { name, v: c[2], lo: c[3], hi: c[4], color: 'var(--b)', tip: `${signed(c[2], 3)} points\nDefenders moved by hand` }; }),
  ], { min: -.1, max: .1, ticks: [-.1, 0, .1], label: t => signed(t, 1), alt: 'Effect of real runs and of defenders moved by hand', left: 160 }) + '<figcaption>Change in dangerous space for team-mates, in points out of 100. Blue: defenders we moved ourselves, as a test.</figcaption>';

  function league() {
    const i = tm('sprint');
    strip('home-teams', TEAMS.map(t => ({ v: t.v[i], name: t.name, color: { 1: 'var(--a)', 13: 'var(--b)' }[t.rank[i]], tip: `${t.name}: ${fmt(t.v[i], 0)} m, ${ordinal(t.rank[i])} of 13` })), { unit: 'Sprint metres per player per 90', digits: 0, alt: 'Sprint distance of the 13 teams', note: 'Each dot is a team, season average.' });
  }
  PAGES.home = {
    draw() { hero.size() && hero.draw(); $('f1-g').innerHTML = unserved(); $('f2-g').innerHTML = transition(); $('f3-g').innerHTML = value(); league(); $('home-player').innerHTML = pizza(playerItem(PLAYERS.filter(p => p.role === 'Center Forward').sort((a, b) => b.n - a.n)[0], 'var(--a)'), PLAYER_LABELS, Math.min(420, boxWidth('home-player'))); },
  };
  hero.size(); hero.load(clip);
}

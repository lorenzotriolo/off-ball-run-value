/* Pitch control in the browser: the same formula as src/offball/pitch_control.py for players standing still.
   tests/test_app.py checks that both give the same value. */
const cells = grid => Array.from({ length: grid.nx * grid.ny }, (_, i) => [-52.5 + grid.cell * (Math.floor(i / grid.ny) + .5), -34 + grid.cell * (i % grid.ny + .5)]);

function controlMap(attack, defence, ball, grid, lab) {
  const power = (p, s, floor) => Math.exp(-lab.beta * Math.max(floor, lab.r + Math.hypot(s[0] - p[0], s[1] - p[1]) / lab.u));
  return cells(grid).map(s => {
    const floor = Math.hypot(s[0] - ball[0], s[1] - ball[1]) / lab.ball;
    let a = 0, d = 0;
    for (const p of attack) a += power(p, s, floor);
    for (const p of defence) d += power(p, s, floor);
    return a / (a + d);
  });
}

/* points of danger-weighted space, 0 to 100 */
const spaceValue = (map, w) => 100 * map.reduce((sum, c, i) => sum + c * w[i], 0) / w.reduce((x, y) => x + y, 0);

/* the sharper weights of Phase 5c: only space more dangerous than where the ball is, over the same constant */
function gainValue(map, w, ball, grid) {
  let near = 0, best = Infinity;
  cells(grid).forEach((s, i) => { const d = Math.hypot(s[0] - ball[0], s[1] - ball[1]); if (d < best) { best = d; near = i; } });
  return 100 * map.reduce((sum, c, i) => sum + c * Math.max(0, w[i] - w[near]), 0) / w.reduce((x, y) => x + y, 0);
}
if (typeof module !== 'undefined') module.exports = { controlMap, spaceValue, gainValue };

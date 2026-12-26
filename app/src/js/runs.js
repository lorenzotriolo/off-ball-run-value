/* Single runs. */
{
  const r = new Replay($('c'), [-54.5, 54.5], LOOK, { ghosts: true, clock: true, map: () => $('map').checked, onframe: t => { $('time').value = t; } }), label = playButton('play', r);
  const stop = () => { r.toggle(false); label(); };
  function choose() {
    const c = CLIPS.find(q => q.type === $('type').value && q.pick === $('pick').value);
    $('time').max = c.pos.length - 1;
    $('facts').innerHTML = [['Match', c.match], ['Above 20 km/h', c.hi + ' m'], ['Distance', c.metres + ' m'], ['Peak speed', c.peak + ' km/h'], ['Estimated change for team-mates', signed(c.effect, 2) + ' points']].map(([k, v]) => `<li>${k}<b>${esc(v)}</b></li>`).join('');
    r.load(c);
  }
  options('type', [...new Set(CLIPS.map(c => c.type))].map(t => [t, TYPE[t]])); $('type').value = 'behind';
  $('type').onchange = $('pick').onchange = choose;
  $('time').oninput = e => { stop(); r.t = +e.target.value; r.draw(); };
  $('map').onchange = e => { $('maphelp').hidden = !e.target.checked; if (e.target.checked) { stop(); r.t = r.end; } r.draw(); };
  choose();
  PAGES.runs = { draw() { if (r.size()) r.draw(); } };
}
